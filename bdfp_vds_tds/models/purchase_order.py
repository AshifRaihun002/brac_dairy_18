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

    @api.depends(
        'order_line.price_subtotal',
        'order_line.tax_amount',
        'order_line.taxes_id',
        'order_line.product_qty',
        'company_id',
        'currency_id'
    )
    def _compute_total_tax(self):
        AccountTax = self.env['account.tax']

        for order in self:
            order_lines = order.order_line.filtered(lambda x: not x.display_type)

            base_lines = [
                line._prepare_base_line_for_taxes_computation()
                for line in order_lines
            ]

            # Tax engine steps
            AccountTax._add_tax_details_in_base_lines(base_lines, order.company_id)
            AccountTax._round_base_lines_tax_details(base_lines, order.company_id)

            # Compute totals
            tax_totals = AccountTax._get_tax_totals_summary(
                base_lines=base_lines,
                currency=order.currency_id or order.company_id.currency_id,
                company=order.company_id,
            )

            order.total_tax = tax_totals['tax_amount_currency']


            order.price_subtotal_wo_tax = tax_totals['base_amount_currency']

    # def _compute_total_tax(self):
    #     for order in self:
    #         order.total_tax = sum(line.tax_amount for line in order.order_line)
    #         order.price_subtotal_wo_tax = order.amount_untaxed - order.total_tax