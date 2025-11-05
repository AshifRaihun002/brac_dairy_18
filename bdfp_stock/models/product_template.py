from odoo import models, fields, api, _
from odoo.exceptions import UserError


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    is_milk = fields.Boolean('Is Milk', default=False, tracking=True)
    is_chemical = fields.Boolean('Is Chemical', default=False, tracking=True)
    is_producer_service_product = fields.Boolean('Is Producer Service Product', default=False, tracking=True)
    is_fuel = fields.Boolean('Is Fuel', default=False, tracking=True)

    @api.constrains('is_milk')
    def _check_unique_is_milk(self):
        for record in self:
            if record.is_milk:
                existing = self.sudo().search([
                    ('is_milk', '=', True),
                    ('id', '!=', record.id)
                ], limit=1)
                if existing:
                    raise UserError(_("Only one product can be marked as milk at a time!"))
