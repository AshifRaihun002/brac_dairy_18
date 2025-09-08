from odoo import models, fields, api, _
from odoo.exceptions import UserError


class ChemicalConsumption(models.Model):
    _name = 'chemical.consumption'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Chemical Consumption'

    name = fields.Char(string="Name", required=True)
    consumption_line_ids = fields.One2many('chemical.consumption.line', 'consumption_id', string="Consumption Lines")
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center", required=True, tracking=True,
                                         domain="[('is_chilling_center', '=', True)]",
                                         default=lambda self: self.env.company.id)
    volume_consumption_ids = fields.One2many('volume.chemical.consumption', 'consumption_id', string="Volume Consumption")


class ChemicalConsumptionLine(models.Model):
    _name = 'chemical.consumption.line'
    _description = 'Chemical Consumption Line'

    consumption_id = fields.Many2one('chemical.consumption', string="Consumption", ondelete='cascade')
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center",
                                         related='consumption_id.chilling_center_id', store=True)
    name = fields.Char(string="Test Name")
    product_id = fields.Many2one('product.product', string="Product")
    uom_id = fields.Many2one('uom.uom', string="Unit of Measure", related='product_id.uom_id', store=True)
    quantity = fields.Float(string="Quantity (Per Can)")

    def unlink(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_('You are not allowed to delete!'))

        return super().unlink()


class VolumeChemicalConsumption(models.Model):
    _name = 'volume.chemical.consumption'
    _description = 'Volume Chemical Consumption'

    name = fields.Char(string="Test Name", required=True)
    product_id = fields.Many2one('product.product', string="Product")
    quantity = fields.Float(string="Quantity")
    uom_id = fields.Many2one('uom.uom', string="Unit of Measure", related='product_id.uom_id', store=True)
    minimum_volume = fields.Float(string="Minimum Volume")
    consumption_id = fields.Many2one('chemical.consumption', string="Consumption", ondelete='cascade')
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center",
                                         related='consumption_id.chilling_center_id', store=True)

    def unlink(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_('You are not allowed to delete!'))

        return super().unlink()
