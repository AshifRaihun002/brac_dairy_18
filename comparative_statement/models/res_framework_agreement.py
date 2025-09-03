from odoo import api, fields, models
from odoo.exceptions import ValidationError


class FrameworkAgreementExt(models.Model):
    _inherit = 'framework.agreement'

    quotation_order_id = fields.Many2one('cs.quotation.order')


class FrameworkAgreementLineExt(models.Model):
    _inherit = 'framework.agreement.line'

    qo_id = fields.Many2one('cs.quotation.order', string='Quotation Order')
    qo_line_id = fields.Many2one('cs.quotation.order.vendor', string='Quotation Order Vendor')

    @api.onchange('lot_id')
    def onchange_lot_id(self):
        for line in self:
            if qo_line_id := line.fp_id.quotation_order_id.qo_vender_ids.filtered(
                    lambda qo_line: qo_line.product_id.id == line.lot_id.product_id.id
            ):
                if not qo_line_id.is_award:
                    raise ValidationError("This Item not Awarded.")
                line.product_id = qo_line_id.product_id.id
                line.product_uom_qty = qo_line_id.product_qty
                line.uom_id = qo_line_id.product_id.uom_id.id
                line.specification = qo_line_id.specification
                line.price_unit = qo_line_id.price_unit
                line.local_price_unit_currency_id = qo_line_id.local_price_unit_currency_id.id
                line.foreign_price_unit = qo_line_id.foreign_price_unit
                line.foreign_price_unit_currency_id = qo_line_id.foreign_price_unit_currency_id.id
            else:
                line.product_id = line.lot_id.product_id.id
                line.product_uom_qty = line.lot_id.product_uom_qty
                line.uom_id = line.lot_id.product_id.uom_id
                line.specification = line.lot_id.specification
                line.price_unit = line.lot_id.price_unit
