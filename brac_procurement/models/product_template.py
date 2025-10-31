from odoo import models, fields, api, _


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    origin = fields.Char(string='Country of Origin')
    is_gift = fields.Boolean(string='Is Gift Product', default=False)
    store_type = fields.Selection([
        ('store', "General Store"),
        ('spare_parts', "Spare Store"),
        ('ho', "Admin Store HO"),
        ('finish_goods', 'Finished Goods'),
        ('spare_store_workshop', 'Spare Sore / Automobile Workshop'),
    ], string='Store', tracking=True, default='store')

    categ_id = fields.Many2one(
        domain="[('store_type', '=', store_type)]",  # 👈 dynamic domain
    )

    @api.onchange('store_type')
    def onchange_store(self):
        for rec in self:
            rec.categ_id = False


class ProductProduct(models.Model):
    _inherit = 'product.product'

    store_type = fields.Selection(related='product_tmpl_id.store_type')


