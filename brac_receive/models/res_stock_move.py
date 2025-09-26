from odoo import models, fields, api


class StockMove(models.Model):
    _inherit = 'stock.move'

    dc_qty = fields.Float(string='DC Qty', required="picking_type_id.code == 'incoming'")
    unit_rate = fields.Float(string='Unit Rate', required="picking_type_id.code == 'incoming'")
    comment = fields.Char(string='Comment', required="picking_type_id.code == 'incoming'")
