from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
from datetime import datetime


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    priority = fields.Selection(
        selection_add=[
            ('1', 'Low'), ('2', 'High'), ('3', 'Urgent'),
        ], ondelete={'1': 'set default', '2': 'set default', '3': 'set default'}
    )

