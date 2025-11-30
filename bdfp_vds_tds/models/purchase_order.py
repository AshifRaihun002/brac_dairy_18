from odoo import models, fields, api, _


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    total_tax = fields.Monetary(
        'Total Tax',
        compute='_compute_total_tax',
        store=True,
        currency_field='currency_id'
    )

    price_subtotal_wo_tax = fields.Monetary(
        'Price Without Tax',
        compute='_compute_total_tax',
        store=True,
        currency_field='currency_id'
    )

    @api.depends('order_line.price_subtotal', 'order_line.tax_amount', 'amount_untaxed')
    def _compute_total_tax(self):
        for order in self:
            order.total_tax = sum(line.tax_amount for line in order.order_line)
            order.price_subtotal_wo_tax = order.amount_untaxed - order.total_tax