from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class AdditionCost(models.TransientModel):
    _name = 'addition.cost'
    _description = "Addition Cost"

    qo_id = fields.Many2one('quotation.order', string='Quotation Order')
    product_id = fields.Many2one('product.product', string='Product', domain=[('product_tmpl_id.type', '=', 'service')])
    product_qty = fields.Float(string='Quantity', digits='Product Unit of Measure', default=1.0)
    unit_price = fields.Float(string='Unit Price')

    def action_save_quotation_line(self):
        self.ensure_one()
        if not self.qo_id or not self.product_id:
            raise ValidationError("Quotation Order and Product must be set.")

        # Create a new quotation.line record
        self.env['quotation.line'].sudo().create({
            'cs_quotation_order_ids': self.qo_id.id,
            'product_id': self.product_id.id,
            'product_qty': self.product_qty,
            'price_unit': self.unit_price,
            'unit_of_measure': self.product_id.uom_id.id,
            'local_price_unit_currency_id': self.qo_id.company_id.currency_id.id,
            'vendor_specification': self.product_id.name,
            'rfq_id': self.qo_id.rfq_id.id if self.qo_id.rfq_id else False,
            'is_addition_cost': True,
        })
