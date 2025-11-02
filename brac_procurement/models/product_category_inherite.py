from odoo import models, fields, api, _

class ProductCategoryInherit(models.Model):
    _inherit = "product.category"

    store_type = fields.Selection([
        ('store', "General Store"),
        ('spare_parts', "Spare Store"),
        ('ho', "Admin Store HO"),
        ('finish_goods', 'Finished Goods'),
        ('spare_store_workshop', 'Spare Sore / Automobile Workshop'),
    ], string='Store', tracking=True, default='store')

    @api.onchange('parent_id')
    def _onchange_parent_id_set_store_type(self):
        """Automatically set store_type from parent category when parent_id changes."""
        if self.parent_id:
            self.store_type = self.parent_id.store_type

    @api.model
    def create(self, vals):
        """Inherit store_type from parent when creating."""
        if vals.get('parent_id') and not vals.get('store_type'):
            parent = self.browse(vals['parent_id'])
            vals['store_type'] = parent.store_type
        return super().create(vals)

    def write(self, vals):
        """If store_type changes, propagate to child categories."""
        res = super().write(vals)

        # When parent store_type changes → update all children recursively
        if 'store_type' in vals:
            for category in self:
                children = self.search([('parent_id', '=', category.id)])
                if children:
                    children.write({'store_type': vals['store_type']})
        return res