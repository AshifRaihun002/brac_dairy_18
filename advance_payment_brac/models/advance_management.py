from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class AdvanceManagement(models.Model):
    _name = 'pasha.advance.management'
    _inherit = ['mail.thread', 'mail.activity.mixin','log.history.mixin']
    _description = 'Advance Management'

    name = fields.Char(string='Name', readonly=True, default='New', copy=False)
    partner_id = fields.Many2one('res.partner', string='Customer')

    sale_order_id = fields.Many2one('sale.order', string='Sale Order')
    sale_order_total = fields.Float(string='Sale Order Total', readonly=True, store=True)
    # account_id = fields.Many2one('account.account', string="Account", tracking=True, default=_get_default_account,domain="[('account_type', '=', 'liability_payable')]")
    account_id = fields.Many2one('account.account', string="Account", tracking=True, store=True, compute='_get_default_account')
    journal_id = fields.Many2one('account.journal', string="Receiving Journal", tracking=True,
                                 domain="[('type', 'in', ['cash', 'bank'])]")
    date_of_advance = fields.Date(string="Date of Advance", default=fields.Date.context_today)
    state = fields.Selection(
        [('draft', 'Draft'), ('approved', 'Approved'), ('approval_pending', 'Approval Pending'),('post', 'Posted'), ('adjusted', 'Adjusted'),
         ('cancel', 'Cancel')],
        string='Status', readonly=True, default='draft', tracking=True)
    note = fields.Text(string="Remarks/Notes")
    advance_amount = fields.Float(string="Advance Amount", required=True)
    advance_amount_from_foreign = fields.Float(string="Advance Amount", compute='_compute_advance_amount_from_foreign',
                                          store=True)
    adjusted_amount = fields.Float(string="Adjusted Amount")
    account_move_id = fields.Many2one('account.move', string='Journal Entries')
    account_reverse_move_id = fields.Many2one('account.move', string='Reverse Journal Entries')
    account_po_reverse_move_id = fields.Many2one('account.move', string='Reverse PO Journal Entries')
    advance_adjustment_history_line_ids = fields.One2many('advance.adjustment.history', 'advance_id',
                                                          string='Advance Adjustment History')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, tracking=True)

    # purchase order definitions:
    purchase_order_id = fields.Many2one('purchase.order', string='Purchase Orders')
    purchase_order_total = fields.Float(string='Purchase Order Total', readonly=True, store=True)
    approval_config_id = fields.Many2one(
        'approval.config', string='Approval TOA', domain="[('approval_type', '=', 'adv_pay')]"
    )
    stage_id = fields.Many2one(
        "approval.line", "Approval Stage", copy=False, tracking=True,
        domain="[('config_id', '=', approval_config_id), ('config_id', '!=', False)]",
    )
    user_can_approve = fields.Boolean(
        "Can Approve", default=False, compute="_compute_user_requisition_can_approve",
    )
    is_user_approver = fields.Boolean(string='Is User Approver', compute='_compute_is_user_approver')

    advance_type = fields.Selection([
        ('sales', 'Sales'),
        ('purchase', 'Purchase'),
    ], string='Advance Type')

    # For LC Operations:
    po_amount_foreign_total = fields.Float(string='PO Total(Foreign)')
    purchase_process = fields.Selection(
        [
            ('local_purchase', 'Local'),
            ('foreign_purchase', 'Foreign')
        ],
        string='Currency Type',
        default='local_purchase',
        required=True
    )
    local_currency = fields.Float(string="Conversion Rate", default=1.0)
    currency_id = fields.Many2one('res.currency', string='Currency')

    advance_approval_history_ids = fields.One2many(
        'approval.history', 'res_id', string="Approval History",
        domain=lambda self: [('res_model', '=', self._name), ('company_id', '=', self.company_id.id)],
    )

    @api.onchange('approval_config_id')
    def onchange_approval_config_id(self):
        for rec in self:
            if rec.approval_config_id:
                rec.stage_id = self.env["approval.line"].search(
                    [('config_id', '=', rec.approval_config_id.id)], limit=1).id

    @api.depends('stage_id.user_ids')
    def _compute_is_user_approver(self):
        for rec in self:
            is_erp_manager = False
            has_approval_access = self.env.user in rec.stage_id.user_ids

            # Check if the current user is in the 'erp_manager' group
            erp_manager_group = self.env.ref('base.group_erp_manager')
            if erp_manager_group and self.env.user in erp_manager_group.users:
                is_erp_manager = True

            rec.is_user_approver = has_approval_access or is_erp_manager
    def _compute_user_requisition_can_approve(self):
        for records in self:
            if records.sudo().stage_id.self_approval:
                if self.env.user in records.stage_id.initiator_id:
                    records.sudo().user_can_approve = True
                    return
            else:
                current_sequence = records.stage_id.sequence
                next_stage = self.env['approval.line'].sudo().search(
                    [
                        ("sequence", ">", current_sequence),
                        ("config_id.approval_type", "=", 'purchase_requisition')
                    ],
                    limit=1,
                )
                records.sudo().user_can_approve = (
                        self.env.user
                        in next_stage.approval_template_ids.mapped("user_ids")
                        + next_stage.approval_template_ids.mapped("group_ids.users")
                )
    def approve_advance(self):
        for record in self:
            # Validation: Check if the approval config exists
            approval_config = record.approval_config_id
            if not approval_config:
                raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))
            current_stage_sequence = record.stage_id.sequence
            next_stages = self.env['approval.line'].sudo().search(
                [
                    ('config_id', '=', approval_config.id),
                    ('sequence', '>', current_stage_sequence),
                ],
                order='sequence asc',
            )
            next_stage = record.stage_id.get_next_stage(record.approval_config_id.id, current_stage_sequence, record.company_id.id)
            has_next_stage = True if len(next_stages) == 1 else False

            record._log_history(
                action_type='authorized',
                stage_id=self.stage_id.id,
                to_stage_id=next_stage.id if next_stage else False,
                note=_("Approved by %s") % self.env.user.name
            )

            # if has_next_stage and self.env.user in record.stage_id.user_ids:
            #     record.is_pnt_show = True  # Show PTN button if applicable

            if next_stage and self.env.user in record.stage_id.user_ids:
                # Move to the next stage and mark state as approval_pending
                record.write({'stage_id': next_stage.id, 'state': 'approval_pending'})
                # Send email if configured to do so

            elif next_stage and self.env.user not in next_stage.user_ids:
                raise UserError(_("You are not allowed to approve this stage."))
            elif record.state == 'approval_pending':
                record.write({'state': 'approved'})
            else:
                raise ValidationError(_("No Approval Remaining"))

    def send_back_note(self):
        """Open wizard to capture send-back note"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Send Back Note'),
            'res_model': 'send.back.wizard',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_note': '',
                'active_id': self.id,
                'active_model': self._name
            },
        }

    @api.depends('local_currency', 'advance_amount')
    def _compute_advance_amount_from_foreign(self):
        for rec in self:
            if rec.purchase_process == 'foreign_purchase':
                rec.advance_amount_from_foreign = rec.advance_amount * rec.local_currency

    @api.onchange('partner_id')
    def _get_default_account(self):
        # return self.env.company.advance_account_id
        if self.advance_type == 'sales':
            self.account_id = self.partner_id.property_account_receivable_id.id

        elif self.advance_type == 'purchase':
            self.account_id = self.partner_id.property_account_payable_id.id

    @api.onchange('sale_order_id')
    def _onchange_sale_order_id(self):
        for rec in self:
            if rec.sale_order_id:
                rec.sale_order_total = rec.sale_order_id.amount_total

    @api.constrains('advance_amount', 'sale_order_id')
    def _check_total_advance_does_not_exceed_so_total(self):
        for rec in self:
            if rec.sale_order_id:
                valid_advances = rec.sale_order_id.advance_ids.filtered(lambda a: a.state == 'post')
                total_advances = sum(valid_advances.mapped('advance_amount'))
                if total_advances > rec.sale_order_id.amount_total:
                    raise UserError(_(
                        "Total advance amount (%.2f) cannot exceed the sale order total (%.2f)."
                    ) % (total_advances, rec.sale_order_id.amount_total))

    # onchange purchase_order_id: purchase_order_total calculation
    @api.onchange('purchase_order_id', 'purchase_process', 'local_currency')
    def _onchange_purchase_order_id(self):
        for rec in self:
            if rec.purchase_order_id:
                if rec.purchase_order_id.purchase_process == 'foreign_purchase' and rec.purchase_order_id.local_currency > 0:
                    rec.purchase_order_total = ((rec.purchase_order_id.amount_total_cc / rec.purchase_order_id.local_currency)
                                                * rec.purchase_order_id.local_currency)

                else:
                    rec.purchase_order_total = rec.purchase_order_id.amount_total

    @api.constrains('advance_amount', 'purchase_order_id')
    def _check_total_advance_does_not_exceed_po_total(self):
        for rec in self:
            if rec.purchase_order_id:
                valid_advances = rec.purchase_order_id.advance_ids.filtered(lambda a: a.state == 'post' or a == rec)
                purchase_total_advances = sum(valid_advances.mapped('advance_amount'))
                if purchase_total_advances > rec.purchase_order_id.amount_total:
                    raise UserError(_(
                        "Total advance amount (%.2f) cannot exceed the purchase order total (%.2f)."
                    ) % (purchase_total_advances, rec.purchase_order_id.amount_total))

    def action_view_account_move(self):
        self.ensure_one()
        return {
            'name': _('Journal Items'),
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'type': 'ir.actions.act_window',
            'domain': [('id', '=', self.account_move_id.id)],
            'context': {'create': False, 'delete': False},
        }

    # reverse so journal advance smart view
    def action_view_reverse_account_move(self):
        self.ensure_one()
        return {
            'name': _('Reverse Journal Items'),
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'type': 'ir.actions.act_window',
            'domain': [('id', '=', self.account_reverse_move_id.id)],
            'context': {'create': False, 'delete': False},
        }


    # reverse PO(Local/Foreign) journal advance smart view
    def action_view_po_reverse_account_move(self):
        self.ensure_one()
        return {
            'name': _('Reverse PO Journal Items'),
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'type': 'ir.actions.act_window',
            'domain': [('id', '=', self.account_po_reverse_move_id.id)],
            'context': {'create': False, 'delete': False},
        }

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # if vals.get('name', _("New")) == _("New"):
            sequence = '/'
            if vals.get('advance_type') == 'sales':
                sequence = self.env['ir.sequence'].next_by_code('advance.payment.sale') or "/"
            elif vals.get('advance_type') == 'purchase':
                sequence = self.env["ir.sequence"].next_by_code("advance.payment.purchase") or "/"
            vals["name"] = sequence

        return super(AdvanceManagement, self).create(vals_list)

    def button_approve_advance(self):
        for rec in self:
            if rec.state == 'draft':
                rec.state = 'approval_pending'

    def button_post_journal_entry(self):
        self.ensure_one()

        if not self.journal_id or not self.account_id:
            raise UserError(_("Please select a payment journal and an account!"))

        if not self.advance_amount:
            raise UserError(_("Please enter an advance amount!"))

        # sale advance post
        if self.advance_type == 'sales':

            move = self.env['account.move'].sudo().create({
                'ref': self.name,
                'date': self.date_of_advance,
                'journal_id': self.journal_id.id,
                'sale_advance_id': self.id,
                'line_ids': [
                    (0, 0, {
                        'partner_id': self.partner_id.id,
                        'account_id': self.journal_id.default_account_id.id,
                        'name': self.name,
                        'debit': self.advance_amount,
                        'credit': 0.0,
                    }),
                    (0, 0, {
                        'partner_id': self.partner_id.id,
                        'account_id': self.account_id.id,
                        'name': self.name,
                        'debit': 0.0,
                        'credit': self.advance_amount,
                    }),
                ],
            })

            move.action_post()
            self.account_move_id = move.id
            self.state = 'post'

        # purchase advance post
        elif self.advance_type == 'purchase':
            if self.purchase_process == 'foreign_purchase':
                move = self.env['account.move'].sudo().create({
                    'ref': self.name,
                    'date': self.date_of_advance,
                    'journal_id': self.journal_id.id,
                    'purchase_advance_id': self.id,
                    'line_ids': [
                        (0, 0, {
                            'partner_id': self.partner_id.id,
                            'account_id': self.journal_id.default_account_id.id,
                            'name': self.name,
                            'debit': 0.0,
                            'credit': self.advance_amount_from_foreign,

                            'amount_currency': -self.advance_amount,
                            'currency_id': self.currency_id.id if self.currency_id else self.env.company.currency_id.id,
                        }),
                        (0, 0, {
                            'partner_id': self.partner_id.id,
                            'account_id': self.account_id.id,
                            'name': self.name,
                            'debit': self.advance_amount_from_foreign,
                            'credit': 0.0,

                            'amount_currency': self.advance_amount,
                            'currency_id': self.currency_id.id if self.currency_id else self.env.company.currency_id.id,
                        }),
                    ],
                })
            else:
                move = self.env['account.move'].sudo().create({
                'ref': self.name,
                'date': self.date_of_advance,
                'journal_id': self.journal_id.id,
                'purchase_advance_id': self.id,
                'line_ids': [
                    (0, 0, {
                        'partner_id': self.partner_id.id,
                        'account_id': self.journal_id.default_account_id.id,
                        'name': self.name,
                        'debit': 0.0,
                        'credit': self.advance_amount,
                    }),
                    (0, 0, {
                        'partner_id': self.partner_id.id,
                        'account_id': self.account_id.id,
                        'name': self.name,
                        'debit': self.advance_amount,
                        'credit': 0.0,
                    }),
                ],
            })

            move.action_post()
            self.account_move_id = move.id
            self.state = 'post'

    def button_cancel_advance(self):
        for rec in self:
            rec.state = 'cancel'

    #return SO advance
    def button_return_so_advance(self):
        self.ensure_one()
        return {
            "name": _("Return Sale Advance"),
            "type": "ir.actions.act_window",
            "res_model": "advance.return.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_advance_id": self.id,
                "default_return_amount": self.advance_amount,
                "default_advance_type": self.advance_type,
            },
        }

   # return PO advance
    def button_return_po_advance(self):

        self.ensure_one()
        return {
            "name": _("Return Purchase Advance"),
            "type": "ir.actions.act_window",
            "res_model": "advance.po.return.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_advance_id": self.id,
                "default_return_amount": self.advance_amount,
                "default_advance_type": self.advance_type,
                "default_purchase_process": self.purchase_process,
                "default_local_currency": self.local_currency,
            },
        }


class AdvanceAdjustmentHistory(models.Model):
    _name = 'advance.adjustment.history'
    _description = 'Advance Adjustment History'

    advance_id = fields.Many2one('pasha.advance.management', string='Advance Reference')
    adjustment_date = fields.Date(string='Adjustment Date')
    adjustment_amount = fields.Float(string='Adjustment Amount')
    invoice_id = fields.Many2one('account.move', string='Invoice')
    sale_order_id = fields.Many2one('sale.order', string='Sales Order')
    purchase_order_id = fields.Many2one('purchase.order', string="Sale's Order")
