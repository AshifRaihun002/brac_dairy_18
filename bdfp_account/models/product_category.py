from odoo import models, fields, api, _


class ProductCategory(models.Model):
    _inherit = 'product.category'

    input_categ_account_id = fields.Many2one('account.account', string='Input Category Account')
