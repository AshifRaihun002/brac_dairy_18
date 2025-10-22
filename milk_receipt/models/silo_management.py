# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class SiloManagement(models.Model):
    """
    Manages milk silos in the dairy.
    Tracks capacity, available space, and other silo-related information.
    """
    _name = 'silo.management'
    _description = 'Silo Management'
    _order = 'name'

    name = fields.Char(string='Silo Name', required=True, tracking=True)
    code = fields.Char(string='Silo Code', required=True, tracking=True)
    capacity_kgs = fields.Float(
        string='Capacity (Kgs)', 
        required=True,
        tracking=True,
        help="Maximum capacity of the silo in kilograms"
    )
    available_space_kgs = fields.Float(
        string='Available Space (Kgs)', 
        compute='_compute_available_space',
        store=True,
        help="Current available space in the silo in kilograms"
    )
    current_quantity = fields.Float(
        string='Current Quantity (Kgs)',
        default=0.0,
        tracking=True,
        help="Current quantity of milk in the silo in kilograms"
    )
    location_id = fields.Many2one(
        'stock.location', 
        string='Location',
        required=True,
        domain="[('usage', '=', 'internal')]"
    )
    active = fields.Boolean(default=True, tracking=True)
    company_id = fields.Many2one(
        'res.company', 
        string='Company',
        default=lambda self: self.env.company,
        required=True
    )
    note = fields.Text(string='Notes')
    state = fields.Selection([
        ('active', 'Active'),
        ('archived', 'Archived'),
    ], string='Status', default='active')

    _sql_constraints = [
        ('name_company_uniq', 'unique (name, company_id)',
         'Silo name must be unique per company!'),
        ('code_company_uniq', 'unique (code, company_id)',
         'Silo code must be unique per company!'),
        ('check_capacity', 'CHECK(capacity_kgs >= 0)',
         'Silo capacity cannot be negative!'),
        ('check_current_quantity', 'CHECK(current_quantity >= 0)',
         'Current quantity cannot be negative!'),
    ]

    @api.depends('capacity_kgs', 'current_quantity')
    def _compute_available_space(self):
        for silo in self:
            silo.available_space_kgs = max(0, silo.capacity_kgs - silo.current_quantity)

    @api.constrains('current_quantity', 'capacity_kgs')
    def _check_quantity_vs_capacity(self):
        for silo in self:
            if silo.current_quantity > silo.capacity_kgs:
                raise ValidationError(_(
                    "Current quantity (%s kgs) cannot exceed silo capacity (%s kgs)") % 
                    (silo.current_quantity, silo.capacity_kgs))

    def add_quantity(self, quantity):
        """
        Add quantity to the silo.
        :param float quantity: Quantity to add in kgs
        :return: True if successful
        """
        self.ensure_one()
        if quantity < 0:
            raise ValidationError(_("Cannot add negative quantity to silo"))
            
        if self.available_space_kgs < quantity:
            raise ValidationError(_(
                "Not enough space in silo. Available: %s kgs, Tried to add: %s kgs") % 
                (self.available_space_kgs, quantity))
                
        self.current_quantity += quantity
        return True

    def remove_quantity(self, quantity):
        """
        Remove quantity from the silo.
        :param float quantity: Quantity to remove in kgs
        :return: True if successful
        """
        self.ensure_one()
        if quantity < 0:
            raise ValidationError(_("Cannot remove negative quantity from silo"))
            
        if self.current_quantity < quantity:
            raise ValidationError(_(
                "Not enough quantity in silo. Current: %s kgs, Tried to remove: %s kgs") % 
                (self.current_quantity, quantity))
                
        self.current_quantity -= quantity
        return True
