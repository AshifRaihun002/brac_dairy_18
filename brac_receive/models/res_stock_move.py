from odoo import models, fields, api


class StockMove(models.Model):
    _inherit = 'stock.move'

    dc_qty = fields.Float(string='DC Qty', default=0.0)
    unit_rate = fields.Float(related='purchase_line_id.price_unit', string='Unit Rate', default=0.0)
    comment = fields.Char(string='Comment', default='')
