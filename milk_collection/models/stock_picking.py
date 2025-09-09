from odoo import models, fields, api, _


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    milk_collection_id = fields.Many2one('milk.collection', string="Milk Collection Reference")


class StockMove(models.Model):
    _inherit = 'stock.move'

    milk_collection_id = fields.Many2one('milk.collection', string="Milk Collection Reference")
    milk_collection_line_id = fields.Many2one('milk.collection.line', string="Milk Collection Line Reference")
