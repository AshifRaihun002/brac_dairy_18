from odoo import models, fields, api
from odoo.exceptions import ValidationError

class FleetVehicleCompartment(models.Model):
    _name = 'fleet.vehicle.compartment'
    _description = 'Vehicle Compartment'
    _order = 'vehicle_id, sequence'

    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle', required=True, ondelete='cascade')
    name = fields.Char(string='Compartment Name', required=True)
    compartment_type = fields.Selection([
        ('fc', 'First Chamber (FC)'),
        ('mc', 'Middle Chamber (MC)'),
        ('rc', 'Rear Chamber (RC)'),
    ], string='Compartment Type', required=True)
    sequence = fields.Integer(string='Sequence', default=10)
    capacity = fields.Float(string='Capacity (Ltr)', required=True)
    seal_number = fields.Char(string='Seal Number')
    current_lock_number = fields.Char(string='Current Lock Number')
    previous_lock_number = fields.Char(string='Previous Lock Number')

    # Status fields
    is_active = fields.Boolean(string='Active', default=True)
    notes = fields.Text(string='Notes')

    @api.depends('compartment_type', 'name')
    def _compute_display_name(self):
        for record in self:
            record.display_name = f"{record.compartment_type} - {record.name}"

    @api.onchange('current_lock_number')
    def _onchange_current_lock_number(self):
        if self._origin.current_lock_number:
            self.previous_lock_number = self._origin.current_lock_number

    @api.constrains('capacity')
    def _check_capacity(self):
        for record in self:
            if record.capacity <= 0:
                raise ValidationError("Capacity must be greater than 0")

    def action_update_seal(self):
        """Update the seal number for this compartment"""
        return {
            'name': 'Update Seal',
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'fleet.vehicle.compartment.seal.wizard',
            'target': 'new',
            'context': {'default_compartment_id': self.id},
        }
