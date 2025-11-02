# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from datetime import datetime, timedelta


class FleetVehicle(models.Model):
    """
    Extend Fleet Vehicle model with CIP-related fields
    """
    _inherit = 'fleet.vehicle'

    # ==================== CIP Related Fields ====================
    last_cip_time = fields.Datetime(
        string='Last CIP Time',
        readonly=True,
        tracking=True,
        help="Timestamp when the last CIP was completed for this vehicle"
    )

    last_cip_id = fields.Many2one(
        'fleet.cip',
        string='Last CIP Record',
        readonly=True,
        ondelete='cascade',
        help="Reference to the last CIP record"
    )

    cip_status = fields.Selection(
        [
            ('clean', 'Clean & Available (<24 hrs)'),
            ('requires_sterilization', 'Requires Sterilization (24-48 hrs)'),
            ('requires_full_cip', 'Requires Full CIP (>48 hrs)'),
            ('unknown', 'Unknown'),
        ],
        string='CIP Status',
        compute='_compute_cip_status',
        store=True,
        help="Current CIP status based on time elapsed since last CIP"
    )

    time_since_last_cip = fields.Float(
        string='Time Since Last CIP (Hours)',
        compute='_compute_time_since_last_cip',
        help="Hours elapsed since the last CIP was completed"
    )

    cip_ids = fields.One2many(
        'fleet.cip',
        'vehicle_id',
        string='CIP Records',
        help="All CIP records for this vehicle"
    )

    cip_count = fields.Integer(
        string='CIP Count',
        compute='_compute_cip_count',
        help="Total number of CIP records for this vehicle"
    )

    # ==================== Computed Fields ====================
    @api.depends('last_cip_time')
    def _compute_time_since_last_cip(self):
        """Calculate time elapsed since last CIP"""
        for vehicle in self:
            if vehicle.last_cip_time:
                now = fields.Datetime.now()
                time_diff = (now - vehicle.last_cip_time).total_seconds() / 3600  # Convert to hours
                vehicle.time_since_last_cip = round(time_diff, 2)
            else:
                vehicle.time_since_last_cip = 0.0

    @api.depends('last_cip_time', 'time_since_last_cip')
    def _compute_cip_status(self):
        """
        Compute CIP status based on time elapsed
        Rules:
        - < 24 hours: Clean and available for dispatch
        - 24-48 hours: Requires sterilization before dispatch
        - > 48 hours: Requires full CIP process
        """
        for vehicle in self:
            if not vehicle.last_cip_time:
                vehicle.cip_status = 'unknown'
            else:
                hours = vehicle.time_since_last_cip
                
                if hours < 24:
                    vehicle.cip_status = 'clean'
                elif 24 <= hours <= 48:
                    vehicle.cip_status = 'requires_sterilization'
                else:  # hours > 48
                    vehicle.cip_status = 'requires_full_cip'

    @api.depends('cip_ids')
    def _compute_cip_count(self):
        """Count CIP records"""
        for vehicle in self:
            vehicle.cip_count = len(vehicle.cip_ids)

    # ==================== Action Methods ====================
    def action_view_cip_records(self):
        """Open CIP records for this vehicle"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('CIP Records'),
            'res_model': 'fleet.cip',
            'view_mode': 'list,form',
            'domain': [('vehicle_id', '=', self.id)],
            'context': {
                'default_vehicle_id': self.id,
                'create': True,
            }
        }


    def action_create_cip(self):
        """Open form to create a new CIP record for this vehicle"""
        self.ensure_one()

        if self.fleet_body_type != 'tanker':
            from odoo.exceptions import UserError
            raise UserError(_("CIP is only applicable for tanker vehicles."))

        view_id = self.env.ref('milk_receipt.view_fleet_cip_form').id

        return {
            'type': 'ir.actions.act_window',
            'name': _('Create CIP'),
            'res_model': 'fleet.cip',
            'view_mode': 'form',
            'views': [(view_id, 'form')],
            'target': 'new',
            'context': {
                'default_vehicle_id': self.id,
            },
        }

    def action_check_cip_status(self):
        """Manual action to check and update CIP status"""
        for vehicle in self:
            if vehicle.fleet_body_type != 'tanker':
                continue
            
            if not vehicle.last_cip_time:
                vehicle.message_post(
                    body=_("No CIP record found for this vehicle."),
                    subject=_("CIP Status Check")
                )
                continue
            
            hours = vehicle.time_since_last_cip
            
            if hours > 48:
                vehicle.write({'state': 'awaiting_cip'})
                vehicle.message_post(
                    body=_("Vehicle requires full CIP process (%.2f hours since last CIP).") % hours,
                    subject=_("CIP Required")
                )
            elif hours > 24:
                vehicle.message_post(
                    body=_("Vehicle requires sterilization (%.2f hours since last CIP).") % hours,
                    subject=_("Sterilization Required")
                )
            else:
                vehicle.message_post(
                    body=_("Vehicle is clean and available (%.2f hours since last CIP).") % hours,
                    subject=_("CIP Status - OK")
                )

    # ==================== Override Methods ====================
    def write(self, vals):
        """Override write to track state changes related to CIP"""
        result = super(FleetVehicle, self).write(vals)
        
        # If state changes to 'awaiting_cip', check if automatic CIP creation is needed
        if vals.get('state') == 'awaiting_cip':
            for vehicle in self:
                if vehicle.fleet_body_type == 'tanker':
                    # Check if there's already a draft/in_progress CIP
                    existing_cip = self.env['fleet.cip'].search([
                        ('vehicle_id', '=', vehicle.id),
                        ('state', 'in', ['draft', 'in_progress'])
                    ], limit=1)
                    
                    if not existing_cip:
                        # Notify that CIP is needed
                        vehicle.message_post(
                            body=_("Vehicle state changed to 'Awaiting CIP'. Please create a CIP record."),
                            subject=_("CIP Required")
                        )
        
        return result
