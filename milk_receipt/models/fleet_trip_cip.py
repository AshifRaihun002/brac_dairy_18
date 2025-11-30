# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, AccessError
from datetime import datetime, timedelta
import logging

_logger = logging.getLogger(__name__)

class FleetTripCIP(models.Model):
    _inherit = 'fleet.trip'
    
    # CIP Related Fields
    cip_count = fields.Integer('CIP Count', compute='_compute_cip_count', store=False)
    last_cip_time = fields.Datetime('Last CIP Time', compute='_compute_last_cip_info', store=True)
    last_cip_id = fields.Many2one('fleet.cip', 'Last CIP', compute='_compute_last_cip_info', store=True)
    time_since_last_cip = fields.Float('Hours Since Last CIP', compute='_compute_time_since_last_cip', store=False)
    cip_status = fields.Selection([
        ('clean', 'Clean'),
        ('requires_sterilization', 'Requires Sterilization'),
        ('requires_full_cip', 'Requires Full CIP'),
        ('unknown', 'Unknown')
    ], string='CIP Status', default='unknown', compute='_compute_cip_status', store=True)
    cip_ids = fields.One2many('fleet.cip', 'fleet_trip_id', 'CIP Records')

    @api.depends('cip_ids')
    def _compute_cip_count(self):
        for trip in self:
            if not trip.id or not trip.ids:  # Handle new records
                trip.cip_count = 0
                continue
                
            cip_count = self.env['fleet.cip'].search_count([
                ('fleet_trip_id', '=', trip.id)
            ])
            trip.cip_count = cip_count

    @api.depends('cip_ids', 'cip_ids.state', 'cip_ids.cip_datetime')
    def _compute_last_cip_info(self):
        for trip in self:
            if not trip.id:  # Handle new records
                trip.last_cip_id = False
                trip.last_cip_time = False
                continue
                
            # Get the last completed CIP for this trip
            last_cip = self.env['fleet.cip'].search([
                ('fleet_trip_id', '=', trip.id),
                ('state', '=', 'completed')
            ], order='cip_datetime desc', limit=1)
            
            trip.last_cip_id = last_cip.id if last_cip else False
            trip.last_cip_time = last_cip.cip_datetime if last_cip else False

    @api.depends('last_cip_time')
    def _compute_time_since_last_cip(self):
        now = fields.Datetime.now()
        for trip in self:
            if trip.last_cip_time:
                delta = now - fields.Datetime.from_string(trip.last_cip_time)
                trip.time_since_last_cip = delta.total_seconds() / 3600  # Convert to hours
            else:
                trip.time_since_last_cip = 0.0

    @api.depends('time_since_last_cip')
    def _compute_cip_status(self):
        for trip in self:
            if not trip.vehicle_id or getattr(trip.vehicle_id, 'fleet_body_type', '') != 'tanker':
                trip.cip_status = 'unknown'
                continue

            if not trip.time_since_last_cip:
                trip.cip_status = 'unknown'
            elif trip.time_since_last_cip < 24:
                trip.cip_status = 'clean'
            elif 24 <= trip.time_since_last_cip < 48:
                trip.cip_status = 'requires_sterilization'
            else:
                trip.cip_status = 'requires_full_cip'

    def action_view_cip_records(self):
        """
        Open the list view of CIP records for this trip's vehicle
        """
        self.ensure_one()
        
        # Check if the model exists at runtime
        cip_model = self.env.get('fleet.cip')
        # if not cip_model:
        #     raise UserError(_('CIP functionality is not available. Please install the required modules.'))
        #
        if not self.vehicle_id:
            raise UserError(_('No vehicle is assigned to this trip.'))
            
        if getattr(self.vehicle_id, 'fleet_body_type', '') != 'tanker':
            raise UserError(_('CIP records are only available for tanker vehicles.'))
            
        return {
            'name': _('CIP Records'),
            'type': 'ir.actions.act_window',
            'res_model': 'fleet.cip',
            'view_mode': 'list,form',
            'domain': [('fleet_trip_id', '=', self.id)],
            'context': {
                'default_vehicle_id': self.vehicle_id.id,
                'default_fleet_trip_id': self.id,
                'search_default_completed': 1,
                'create': self.env.user.has_group('milk_receipt.group_cip_user'),
            },
        }

    def action_create_cip(self):
        """
        Open the CIP form to create a new CIP record for this trip
        This method will be called from the button in the fleet.trip form view
        """
        self.ensure_one()
        
        # Check if the user has access to create CIP records
        if not self.env.user.has_group('milk_receipt.group_cip_user'):
            raise AccessError(_('You do not have permission to create CIP records.'))
        
        # Get the fleet.cip action from the milk_receipt module
        action = self.env.ref('milk_receipt.action_fleet_cip', raise_if_not_found=False)
        if not action:
            raise UserError(_('Could not find the CIP form. Please make sure the milk_receipt module is installed.'))
        
        # Prepare the context with default values
        action_vals = action.sudo().read()[0]
        action_vals.update({
            'context': {
                'default_vehicle_id': self.vehicle_id.id,
                'default_fleet_trip_id': self.id,
                'default_state': 'draft',
                'form_view_initial_mode': 'edit',
            },
            'target': 'current',
        })
        
        return action_vals

    def action_check_cip_status(self):
        self.ensure_one()
        self._compute_cip_status()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'CIP Status',
                'message': f'CIP Status: {dict(self._fields["cip_status"].selection).get(self.cip_status)}',
                'sticky': False,
                'type': 'info',
            }
        }
