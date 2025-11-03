from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class InheritPurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    total_advance = fields.Float(compute='_compute_total_advance', string='Total Advance', store=True)
    advance_payment_ids = fields.One2many('account.payment', 'purchase_order_id', string='Advance Payments')
    advance_payment_count = fields.Integer(compute='_compute_advance_payment_count', string='Advance Payment (Total)',
                                           store=True)

    @api.depends('advance_payment_ids')
    def _compute_advance_payment_count(self):
        for order in self:
            order.advance_payment_count = len(order.advance_payment_ids.filtered(lambda x:x.is_advance)) if order.advance_payment_ids else 0

    def action_view_advance_payments(self):
        self.ensure_one()
        return {
            'name': _('Advance Payments'),
            'type': 'ir.actions.act_window',
            'view_mode': 'list,form',
            'res_model': 'account.payment',
            'domain': [('purchase_order_id', '=', self.id), ('is_advance', '=', True), ('state', 'in', ['draft', 'paid', 'in_process'])],
            'context': {'create': False, 'delete': False},
        }

    # @api.depends('advance_ids.advance_amount', 'advance_ids.advance_amount_from_foreign', 'advance_ids.state')

    def button_create_advance_payment(self):
        self.ensure_one()
        existing_advance_ids = self.env['account.payment'].search([('is_advance', '=', True), ('purchase_order_id', '=', self.id)])
        existing_advance_amounts = sum(p.amount for p in existing_advance_ids)
        if existing_advance_amounts >= self.advance_amount:
            raise ValidationError(_('There is already existing advance for this purchase order'))
        return {
            'name': _('Advance Payment'),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'account.payment',
            'target': 'current',
            'context': {
                'default_purchase_order_id': self.id,
                'default_payment_type': 'outbound',
                'default_amount': self.advance_amount,
                'default_partner_type': 'supplier',
                'default_is_advance': True,
                # 'default_purchase_process': self.purchase_process,
                # 'default_local_currency': self.local_currency if self.purchase_process == 'foreign_purchase' else 0.0,
                # 'default_po_amount_foreign_total': self.amount_total_cc / self.local_currency
                #                                     if self.local_currency > 0 and self.purchase_process == 'foreign_purchase'
                # else self.amount_total,
                # 'default_currency_id': self.currency_id.id,
                'default_partner_id': self.partner_id.id,
                'default_date': fields.Date.context_today(self),
                'default_company_id': self.company_id.id
            }
        }

