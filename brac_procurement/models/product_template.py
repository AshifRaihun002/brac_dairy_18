from odoo import models, fields, api, _


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    origin = fields.Char(string='Country of Origin')