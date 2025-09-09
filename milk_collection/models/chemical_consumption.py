from odoo import models, fields, api, _
from odoo.exceptions import UserError


class ChemicalConsumption(models.Model):
    _name = 'chemical.consumption'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Chemical Consumption'

    name = fields.Char(string="Name", required=True)
    consumption_line_ids = fields.One2many('chemical.consumption.line', 'consumption_id', string="Consumption Lines")


class ChemicalConsumptionLine(models.Model):
    _name = 'chemical.consumption.line'
    _description = 'Chemical Consumption Line'

    consumption_id = fields.Many2one('chemical.consumption', string="Consumption", ondelete='cascade')
    name = fields.Char(string="Test Name")
    product_id = fields.Many2one('product.product', string="Product")
    uom_id = fields.Many2one('uom.uom', string="Unit of Measure", related='product_id.uom_id', store=True)
    quantity = fields.Float(string="Quantity")

    def unlink(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_('You are not allowed to delete!'))

        return super().unlink()
