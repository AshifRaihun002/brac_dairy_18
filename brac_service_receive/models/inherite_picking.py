from odoo import models, fields, api, _


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    is_service_receipt = fields.Boolean('Is Service Receipt')
    service_receipt_date = fields.Datetime('Service Completion Date')