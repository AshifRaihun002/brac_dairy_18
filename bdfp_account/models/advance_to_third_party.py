from odoo import api, fields, models, _
from odoo.exceptions import UserError
from dateutil.relativedelta import relativedelta


class AdvanceToThirdParty(models.Model):
    _name = 'advance.third.party'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Advance To Third Party'
    _order = 'id desc'

    name = fields.Char(string="Ref", readonly=True, default='New', required=True, copy=False)
    company_id = fields.Many2one('res.company', string='Chilling Center', default=lambda self: self.env.company,
                                 tracking=True, required=True)
    partner_id = fields.Many2one('res.partner', string="Third Party", tracking=True, check_company=True)
    sequence = fields.Integer(string='Sequence', help="Used to order stages")
    date = fields.Date(string="Date of Payment", help="Date of the Advance", tracking=True)
    total_month = fields.Integer(string="Total Month", help="Total Month of the Advance", tracking=True)
    total_amount = fields.Float(string="Total Amount", required=True, help="Total Amount of the Advance", tracking=True)
    monthly_adjustment = fields.Float(string="Monthly Adjustment", help="Monthly Adjustment of the Advance",
                                      tracking=True, compute="_compute_monthly_adjustment")
    total_adjusted = fields.Float(string="Total Adjusted", help="Total Adjusted Amount of the Advance", tracking=True,
                                  compute="_compute_total_adjusted")
    total_remaining = fields.Float(string="Total Remaining", help="Total Remaining Amount of the Advance",
                                   tracking=True, compute="_compute_total_remaining", store=True)
    total_month_adjusted = fields.Integer(string="Total Month Adjusted", help="Total Month Adjusted of the Advance",
                                          tracking=True, compute="_compute_total_month_adjusted")
    total_month_remaining = fields.Integer(string="Total Month Remaining", help="Total Month Remaining of the Advance",
                                           tracking=True, compute="_compute_total_month_remaining", store=True)
    adjustment_start_date = fields.Date(string="Adjustment Start Date", help="Adjustment Start Date of the Advance",
                                        tracking=True)
    adjustment_line_ids = fields.One2many('adjustment.line', 'advance_id', string="Adjustment Lines")

    journal_id = fields.Many2one('account.journal', string="Expense Journal", help="Journal for Expense"
                                 , domain=[('type', '=', 'general')], check_company=True)
    debit_account_id = fields.Many2one('account.account', string="Advance to Third Party Account", check_company=True)
    expense_account_id = fields.Many2one('account.account', string="Expense Account", check_company=True)
    account_move_ids = fields.One2many('account.move', 'advance_to_third_party_id', string="Payments")
    payment_count = fields.Integer(string="Payment Count", compute='_compute_payment_count')
    approval_stage_id = fields.Many2one('approval.line', string="Approval Stage",
                                        domain="[('approval_type', '=', 'advance_to_third_party'), ('company_id', '=', company_id)]",
                                        readonly=True, help="Current approval stage.", compute='_compute_approval_stage', store=True)
    state = fields.Selection([('draft', 'Draft'), ('approval_pending', 'Approval Pending'), ('approved', 'Approved'),
                              ('paid', 'Paid'), ('return', 'Returned'), ('cancel', 'Cancelled')], default='draft',
                             string="Status", readonly=True, copy=False, tracking=True)
    attp_approval_history_ids = fields.One2many('attp.approval.history', 'attp_id',
                                                string="Approval History")
    opening_amount = fields.Float(string="Opening Amount", help="Opening Amount of the Advance", tracking=True)
    already_adjusted_month = fields.Integer(string="Already Adjusted Month",
                                            help="Already Adjusted Month of the Advance", tracking=True)
    schedule_generated = fields.Boolean(string="Schedule Generated", default=False)
    paid_amount = fields.Float(string="Paid Amount", help="Paid Amount of the Advance", tracking=True)
    return_amount = fields.Float(string="Return Amount", help="Return Amount of the Advance", tracking=True)
    due_payment = fields.Float(string="Due Payment", help="Due Payment of the Advance", compute="_compute_due_payment", store=True)

    @api.depends('company_id')
    def _compute_approval_stage(self):
        for rec in self:
            if rec.company_id:
                first_stage = self.env['approval.line'].sudo().search(
                    [
                        ('config_id.approval_type', '=', 'advance_to_third_party'),
                        ('config_id.company_id', '=', rec.company_id.id)
                    ],
                    order="sequence asc",
                    limit=1
                )
                rec.approval_stage_id = first_stage.id if first_stage else False
            else:
                rec.approval_stage_id = False

    @api.depends('total_amount', 'paid_amount')
    def _compute_due_payment(self):
        for rec in self:
            if rec.total_amount or rec.paid_amount:
                rec.due_payment = rec.total_amount - rec.paid_amount
            else:
                rec.due_payment = 0

    def button_cancel(self):
        for rec in self:
            rec.state = 'cancel'

    def _log_approval_history(self, from_stage, to_stage, company_id, notes=''):
        self.env['attp.approval.history'].sudo().create({
            'name': f"Approval moved from {from_stage.name} to {to_stage.name}",
            'date': fields.Datetime.now(),
            'from_stage_id': from_stage.id,
            'to_stage_id': to_stage.id,
            'company_id': company_id.id,
            'user_id': self.env.user.id,
            'attp_id': self.id,
            'notes': notes
        })

    def action_approve_stage(self):
        self.ensure_one()
        current_stage = self.approval_stage_id
        next_stage = self.env['approval.line'].sudo().search([
            ('config_id.approval_type', '=', 'advance_to_third_party'),
            ('sequence', '>', current_stage.sequence),
            ('company_id', '=', self.company_id.id)
        ], order='sequence', limit=1)

        if next_stage and self.env.user in current_stage.user_ids:
            self._log_approval_history(current_stage, next_stage, self.company_id)
            self.approval_stage_id = next_stage.id
            self.state = 'approval_pending'
        elif next_stage and not self.env.user in current_stage.user_ids:
            raise UserError("You are not allowed to approve this stage.")
        elif not next_stage and not self.env.user in current_stage.user_ids:
            raise UserError("You are not allowed to approve this stage.")
        else:
            self.write({
                'state': 'approved'
            })

    def action_sent_back(self, notes='', company_id=None):
        self.ensure_one()
        current_stage = self.approval_stage_id

        previous_stage = self.env['approval.line'].sudo().search([
            ('config_id.approval_type', '=', 'advance_to_third_party'),
            ('sequence', '<', current_stage.sequence),
            ('company_id', '=', company_id.id)
        ], order='sequence DESC', limit=1)

        if not previous_stage:
            raise UserError(_("This is the first stage, you cannot send it back further."))

        if previous_stage and self.env.user in current_stage.user_ids:
            self._log_approval_history(current_stage, previous_stage, company_id, notes=notes)
            self.approval_stage_id = previous_stage.id
            self.state = 'approval_pending'
        else:
            raise UserError(_("You are not allowed to send this record back to the previous stage."))

    def button_sent_back(self):
        return {
            'name': "Approval Send Back",
            'type': 'ir.actions.act_window',
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'approval.sent.back.wizard.lease.land',
            'view_id': self.env.ref('bdfp_account.sent_back_wizard_form').id,
            'context': {'default_company_id': self.company_id.id},
            'target': 'new',
        }

    @api.depends('account_move_ids')
    def _compute_payment_count(self):
        for record in self:
            record.payment_count = len(record.account_move_ids) if record.account_move_ids else 0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals["name"] = self.env["ir.sequence"].next_by_code("advance.third.party") or _("New")

        return super().create(vals_list)

    def button_generate_adjustment_schedule(self):
        self.ensure_one()
        if self.adjustment_line_ids:
            raise UserError(_("Adjustment Schedules are already generated!"))

        if not self.total_month:
            raise UserError(_("Please enter total month!"))

        if not self.monthly_adjustment:
            raise UserError(_("Please enter monthly adjustment!"))

        if not self.adjustment_start_date:
            raise UserError(_("Please enter adjustment start date!"))

        adjustment_date = self.adjustment_start_date

        for i in range(self.total_month_remaining):
            sequence = self.name + '/' + 'AS-%04d' % (i + 1)
            self.adjustment_line_ids.sudo().create({
                'name': sequence,
                'advance_id': self.id,
                'date': adjustment_date,
                'amount': self.monthly_adjustment,
                'status': 'due'
            })

            adjustment_date = adjustment_date + relativedelta(months=1)

        self.message_post(body=_(f"Adjustment Schedule generated successfully by {self.env.user.name}"))
        self.schedule_generated = True

    @api.depends('total_remaining', 'total_month_remaining')
    def _compute_monthly_adjustment(self):
        for record in self:
            if record.total_month_remaining:
                record.monthly_adjustment = record.total_remaining / record.total_month_remaining
            else:
                record.monthly_adjustment = 0

    @api.depends('adjustment_line_ids.amount', 'adjustment_line_ids.status', 'opening_amount')
    def _compute_total_adjusted(self):
        for record in self:
            total_adjusted = sum(line.amount for line in record.adjustment_line_ids if line.status == 'adjusted')
            if record.opening_amount:
                record.total_adjusted = total_adjusted + record.opening_amount
            else:
                record.total_adjusted = total_adjusted

    @api.depends('total_amount', 'total_adjusted')
    def _compute_total_remaining(self):
        for record in self:
            record.total_remaining = record.total_amount - record.total_adjusted

    @api.depends('adjustment_line_ids.status', 'already_adjusted_month')
    def _compute_total_month_adjusted(self):
        for record in self:
            month_adjusted = len(record.adjustment_line_ids.filtered(
                lambda line: line.status == 'adjusted'
            ))
            if record.already_adjusted_month:
                record.total_month_adjusted = month_adjusted + record.already_adjusted_month
            else:
                record.total_month_adjusted = month_adjusted

    @api.depends('total_month', 'total_month_adjusted')
    def _compute_total_month_remaining(self):
        for record in self:
            record.total_month_remaining = record.total_month - record.total_month_adjusted

    def button_register_payment(self):
        return {
            'name': "Register Payment",
            'type': 'ir.actions.act_window',
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'payment.wizard',
            'view_id': self.env.ref('bdfp_account.payment_wizard_view_form').id,
            'target': 'new',
            'context': {'default_attp_id': self.id, 'default_due_payment': self.due_payment, 'default_company_id': self.company_id.id}
        }

    def action_view_payment_moves(self):
        self.ensure_one()
        action = {
            'name': _('Account Moves'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('advance_to_third_party_id', '=', self.id)],
            'context': dict(self._context, create=False, delete=False),
        }
        return action

    def unlink(self):
        for record in self:
            if record.state != 'draft':
                raise UserError(_("You can only delete a draft record."))
        return super().unlink()

    def button_return_advance(self):
        return {
            'name': "Return Advance",
            'type': 'ir.actions.act_window',
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'advance.third.party.return.wizard',
            'view_id': self.env.ref('bdfp_account.return_advance_wizard_view_form').id,
            'target': 'new',
            'context': {
                'default_attp_id': self.id,
                'default_company_id': self.company_id.id,
                'default_amount': self.total_remaining
            }
        }
