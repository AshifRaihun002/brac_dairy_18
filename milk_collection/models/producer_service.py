from odoo import api, fields, models, _


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    is_producer_service = fields.Boolean(string='Producer Service Sale', default=False)
