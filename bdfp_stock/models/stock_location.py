from odoo import models, fields, api, _


class StockLocation(models.Model):
    _inherit = 'stock.location'

    is_cooling_tanker = fields.Boolean(string='Cooling Tanker', default=False)
