from odoo import api, models, fields, _


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    rebate_applicable = fields.Boolean(string='Rebate Applicable', default=False)