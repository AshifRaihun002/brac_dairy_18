# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    iou_account_id = fields.Many2one('account.account', string='IOU Account')


class ReturnWizard(models.TransientModel):
    _name = 'return.wizard'
    _description = 'Return Wizard'

    iou_request_id = fields.Many2one('iou.request', string='IOU Request')
    return_amount = fields.Float(string='Return Amount')
    return_journal_id = fields.Many2one('account.journal', domain="[('type', 'in', ('bank', 'cash'))]",
                                        string='Return Journal')
    return_date = fields.Date(string='Return Date', default=fields.Date.context_today)

    def action_return(self):
        for record in self:
            record.iou_request_id.write({'state': 'return'})


class AdvanceReason(models.Model):
    """
    This model stores the configurable reasons for an advance.
    Users can add or modify reasons from the UI.
    """
    _name = 'advance.reason'
    _description = 'Reason for Advance'
    _order = 'name'

    name = fields.Char(string='Reason', required=True, translate=True)
    active = fields.Boolean(default=True, help="Set active to false to hide this reason without removing it.")


class IouRequest(models.Model):
    """
    Manages the IOU request and disbursement process.
    """
    _name = 'iou.request'
    _description = 'IOU Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name desc'

    # --- Fields ---
    name = fields.Char(string='IOU Request ID', copy=False,
                       default=lambda self: _("New"))
    iou_type = fields.Selection([
        ('driver', 'Driver'),
        ('employee', 'Employee'),
        ('staff', 'Staff'),
    ], string='IOU For', default='employee', tracking=True)
    employee_id = fields.Many2one('hr.employee', string='Employee',
                                  default=lambda self: self.env['hr.employee'].search(
                                      [('user_id', '=', self.env.user.id)], limit=1), tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', related='employee_id.department_id',
                                    store=True, readonly=True)
    request_date = fields.Date(string='Request Date', default=fields.Date.context_today, tracking=True)
    # trip_ids = fields.Many2many('fleet.trip', string='Related Trips', tracking=True)
    # reason_for_advance = fields.Selection([
    #     ('field_visit', 'Field Visit'),
    #     ('ta_da', 'TA/DA'),
    #     ('other', 'Other'),
    # ], string='Reason for Advance', tracking=True)

    reason_for_advance = fields.Many2one('advance.reason', string='Reason for Advance', tracking=True)
    supervisor_id = fields.Many2one('hr.employee', string='Supervisor', tracking=True,related='employee_id.parent_id',store=True)
    dep_head_id = fields.Many2one('hr.employee', string='Department Head', tracking=True,related='employee_id.department_id.manager_id',store=True)
    description = fields.Text(string='Description')
    requested_amount = fields.Float(string='Requested Amount', tracking=True)

    @api.constrains('requested_amount')
    def _check_requested_amount(self):
        for record in self:
            if record.requested_amount <= 0:
                raise ValidationError(_("Requested Amount must be greater than zero."))

    # line_ids = fields.One2many(
    #     # MODIFIED: Renamed relation
    #     'iou.request.line',
    #     'iou_request_id',
    #     string='Expense Lines',
    #     states={'pending_approval': [('readonly', True)], 'approved': [('readonly', True)],
    #             'disbursed': [('readonly', True)], 'settled': [('readonly', True)], 'cancelled': [('readonly', True)]}
    # )
    approved_by_id = fields.Many2one('res.users', string='Approved By',tracking=True, copy=False)
    disbursement_date = fields.Date(string='Disbursement Date', copy=False)
    related_journal_entry_id = fields.Many2one('account.move', string='Disbursed Journal Entry',
                                               copy=False)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('pending_approval_manager', 'Pending Approval For Manager'),
        ('pending_approval_acc', 'Pending Approval For Accounts'),
        ('approved', 'Approved'),
        ('disbursed', 'Disbursed'),
        ('settled', 'Settled'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True)
    iou_account_id = fields.Many2one('account.account', string="IOU Advance Account",
                                     related='employee_id.iou_account_id', tracking=True)
    payment_journal_id = fields.Many2one('account.journal', string='Payment Journal',
                                         domain="[('type', 'in', ('bank', 'cash'))]", tracking=True)

    # @api.depends('line_ids.expense_amount')
    # def _compute_requested_amount(self):
    #     for rec in self:
    #         rec.requested_amount = sum(rec.line_ids.mapped('expense_amount'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                company = self.env['res.company'].sudo().browse(vals['chilling_center_id']) if vals.get(
                    'chilling_center_id') else self.env.company

                prefix = ''.join(word[0] for word in company.name.split() if word).upper()
                # prefix += '-INT' if vals.get('loan_type') == 'internal' else '-EXT'

                seq = self.env['ir.sequence'].next_by_code('iou.request') or '000000'

                vals['name'] = f"{prefix}-IOU-{seq}"

        return super().create(vals_list)

    # def action_submit_for_approval(self):
    #     self.ensure_one()
    #     if not self.line_ids:
    #         raise ValidationError(_('You must add at least one expense line.'))
    #     if self.requested_amount <= 0:
    #         raise ValidationError(_('Total Requested Amount must be greater than zero.'))
    #     self.write({'state': 'pending_approval'})

    def action_confirm(self):
        self.write({'state': 'pending_approval_manager'})

    def action_approve(self):
        self.write({'state': 'approved', 'approved_by_id': self.env.user.id})

    def action_approve_manager(self):
        self.write({'state': 'pending_approval_acc', 'approved_by_id': self.env.user.id})

    # def action_approve_acc(self):
    #     self.write({'state': 'approved_acc', 'approved_by_id': self.env.user.id})

    def action_disburse(self):
        self.ensure_one()
        # if self.disbursed_amount > self.requested_amount or self.disbursed_amount<=0:
        #     raise UserError(_('Disbursed Amount must be less than Requested Amount.'))
        if not self.iou_account_id or not self.payment_journal_id:
            raise UserError(_('Please select the IOU Advance Account and Payment Journal.'))
        journal_entry = self._create_journal_entry()
        self.write({
            'state': 'disbursed',
            'disbursement_date': fields.Date.context_today(self),
            'related_journal_entry_id': journal_entry.id,
        })

    def _create_journal_entry(self):
        self.ensure_one()
        move_vals = {
            'ref': self.name,
            'journal_id': self.payment_journal_id.id,
            'date': fields.Date.context_today(self),
            'line_ids': [
                (0, 0, {'name': f'IOU Advance for {self.employee_id.name}', 'account_id': self.iou_account_id.id,
                        'debit': self.requested_amount, 'credit': 0.0}),
                (0, 0, {'name': f'IOU Advance for {self.employee_id.name}',
                        'account_id': self.payment_journal_id.default_account_id.id, 'debit': 0.0,
                        'credit': self.requested_amount}),
            ],
        }
        move = self.env['account.move'].sudo().create(move_vals)
        move.action_post()
        return move

    def action_settle(self):
        self.write({'state': 'settled'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def action_reset_to_draft(self):
        self.write({'state': 'draft'})

#
# class IouRequestLine(models.Model):
#     _name = 'iou.request.line'
#     _description = 'IOU Request Line'
#
#     iou_request_id = fields.Many2one(
#         # MODIFIED: Renamed relation
#         'iou.request',
#         string='IOU Request',
#         ondelete='cascade'
#     )
#     name = fields.Char(string='Purpose', )
#     expense_date = fields.Date(string='Expense Date', default=fields.Date.context_today)
#     expense_amount = fields.Float(string='Amount', )
#     account_id = fields.Many2one('account.account', string='Expense Account', required=False)
