from odoo import models, fields, api, _


class InheritPurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    advance_ids = fields.One2many('pasha.advance.management', 'purchase_order_id', string='Advance-Payments')
    advance_count = fields.Integer(compute='_compute_advance_count', string='Advance Payments (Total)', store=True)
    total_advance = fields.Float(compute='_compute_total_advance', string='Total Advance', store=True)
    advance_payment_ids = fields.One2many('account.payment', 'purchase_order_id', string='Advance Payments')
    advance_payment_count = fields.Integer(compute='_compute_advance_payment_count', string='Advance Payment (Total)',
                                           store=True)

    @api.depends('advance_payment_ids')
    def _compute_advance_payment_count(self):
        for order in self:
            order.advance_payment_count = len(order.advance_payment_ids) if order.advance_payment_ids else 0

    def action_view_advance_payments(self):
        self.ensure_one()
        return {
            'name': _('Advance Payments'),
            'type': 'ir.actions.act_window',
            'view_mode': 'list,form',
            'res_model': 'account.payment',
            'domain': [('purchase_order_id', '=', self.id)],
            'context': {'create': False, 'delete': False},
        }

    def _prepare_bills_vals(self):
        self.ensure_one()
        bill_vals = super()._prepare_bills_vals()
        if self.advance_ids:
            bill_vals.update({
                'purchase_advance_ids': [(6, 0, self.advance_ids.ids)],
                'purchase_order_id': self.id
            })
        return bill_vals

    # @api.depends('advance_ids.advance_amount', 'advance_ids.advance_amount_from_foreign', 'advance_ids.state')
    @api.depends(
        'advance_ids.advance_amount',
        'advance_ids.state',
        'advance_ids.advance_adjustment_history_line_ids.adjustment_amount'
    )
    def _compute_total_advance(self):
        for order in self:
            po_total_advance = 0.0
            for adv in order.advance_ids:
                if adv.state in ['post', 'adjusted']:
                    adv_total = adv.advance_amount
                    adjustments = sum(adv.advance_adjustment_history_line_ids.mapped('adjustment_amount'))
                    adv_total += adjustments
                    po_total_advance += adv_total
            order.total_advance = po_total_advance

    @api.depends('advance_ids')
    def _compute_advance_count(self):
        for order in self:
            order.advance_count = len(order.advance_ids) if order.advance_ids else 0

    # def button_create_advance_payment(self):
    #     self.ensure_one()
    #     return {
    #         'name': _('Advance Payment'),
    #         'type': 'ir.actions.act_window',
    #         'view_mode': 'form',
    #         'res_model': 'pasha.advance.management',
    #         'target': 'current',
    #         'context': {
    #             'default_purchase_order_id': self.id,
    #             'default_advance_type': 'purchase',
    #
    #             'default_purchase_process': self.purchase_process,
    #             'default_local_currency': self.local_currency if self.purchase_process == 'foreign_purchase' else 0.0,
    #             'default_po_amount_foreign_total': self.amount_total_cc / self.local_currency
    #                                                 if self.local_currency > 0 and self.purchase_process == 'foreign_purchase'
    #             else self.amount_total,
    #             'default_currency_id': self.currency_id.id,
    #
    #
    #             'default_partner_id': self.partner_id.id,
    #             'default_date_of_advance': fields.Date.context_today(self),
    #         }
    #     }

    def button_create_advance_payment(self):
        self.ensure_one()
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

