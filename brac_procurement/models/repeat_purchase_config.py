from datetime import datetime

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

class RepeatPurchaseConfig(models.Model):
    _name = 'repeat.purchase.config'
    _description = 'Repeat Purchase Configuration'

    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    repeat_purchase_percentage = fields.Float(
        string='Repeat Purchase Percentage',
        default=50.0,
        help="Percentage of the last purchase quantity that must be maintained for repeat purchases"
    )
    is_active = fields.Boolean(string='Active', default=True)

    _sql_constraints = [
        ('percentage_range', 'CHECK(repeat_purchase_percentage >= 0 AND repeat_purchase_percentage <= 100)',
         'Percentage must be between 0 and 100!'),
    ]