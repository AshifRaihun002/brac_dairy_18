from odoo import models, fields, api, _
from odoo.exceptions import UserError


class AdvanceManagement(models.Model):
    _name = 'pasha.advance.management'
    _inherit = ['mail.thread', 'mail.activity.mixin']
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
        [('draft', 'Draft'), ('approved', 'Approved'), ('post', 'Posted'), ('adjusted', 'Adjusted'),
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
    local_currency = fields.Float(string="Conversion Rate", default=0.0)
    currency_id = fields.Many2one('res.currency', string='Currency')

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
                rec.state = 'approved'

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
