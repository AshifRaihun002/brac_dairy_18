# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class QCChemicalConsumption(models.Model):
    _name = 'qc.chemical.consumption'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'QC Chemical Consumption'

    name = fields.Char(string="Name", required=True, tracking=True)
    company_id = fields.Many2one(
        'res.company',
        string="Company",
        required=True,
        tracking=True,
        default=lambda self: self.env.company.id
    )
    consumption_line_ids = fields.One2many(
        'qc.chemical.consumption.line',
        'consumption_id',
        string="Chemical Consumption Lines"
    )
    own_milk_consumption_line_ids = fields.One2many(
        'own.chemical.consumption.line',
        'consumption_id',
        string="Own Milk Chemical Consumption Lines"
    )
    active = fields.Boolean(string="Active", default=True, tracking=True)

    _sql_constraints = [
        ('name_company_unique', 'unique(name, company_id)', 'QC Chemical Consumption name must be unique per company!')
    ]


class QCChemicalConsumptionLine(models.Model):
    _name = 'qc.chemical.consumption.line'
    _description = 'QC Chemical Consumption Line'

    consumption_id = fields.Many2one(
        'qc.chemical.consumption',
        string="Consumption",
        ondelete='cascade',
        required=True
    )
    company_id = fields.Many2one(
        'res.company',
        string="Company",
        related='consumption_id.company_id',
        store=True
    )
    name = fields.Char(string="Test Name", required=True)
    product_id = fields.Many2one(
        'product.product',
        string="Chemical Product",
        domain="[('|'),('is_chemical', '=', True),('is_milk', '=', True)]",
        required=True
    )
    uom_id = fields.Many2one(
        'uom.uom',
        string="Unit of Measure",
        related='product_id.uom_id',
        store=True
    )
    quantity = fields.Float(
        string="Quantity Per Test",
        required=True,
        help="Quantity of chemical consumed per quality check test"
    )

    @api.constrains('quantity')
    def _check_quantity(self):
        for record in self:
            if record.quantity <= 0:
                raise UserError(_('Quantity must be greater than zero!'))

    def unlink(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_('You are not allowed to delete!'))
        return super().unlink()


class OwnMilkChemicalConsumptionLine(models.Model):
    _name = 'own.chemical.consumption.line'
    _description = 'QC Chemical Consumption Line'

    consumption_id = fields.Many2one(
        'qc.chemical.consumption',
        string="Consumption",
        ondelete='cascade',
        required=True
    )
    company_id = fields.Many2one(
        'res.company',
        string="Company",
        related='consumption_id.company_id',
        store=True
    )
    name = fields.Char(string="Test Name", required=True)
    product_id = fields.Many2one(
        'product.product',
        string="Chemical Product",
        domain="[('|'),('is_chemical', '=', True),('is_milk', '=', True)]",
        required=True
    )
    uom_id = fields.Many2one(
        'uom.uom',
        string="Unit of Measure",
        related='product_id.uom_id',
        store=True
    )
    quantity = fields.Float(
        string="Quantity Per Test",
        required=True,
        help="Quantity of chemical consumed per quality check test"
    )

    @api.constrains('quantity')
    def _check_quantity(self):
        for record in self:
            if record.quantity <= 0:
                raise UserError(_('Quantity must be greater than zero!'))

    def unlink(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_('You are not allowed to delete!'))
        return super().unlink()