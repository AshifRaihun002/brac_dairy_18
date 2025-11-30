# -*- coding: utf-8 -*-

import logging
from odoo import models, fields, api, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

class FleetTrip(models.Model):
    _inherit = 'fleet.trip'
    
    # Field to store the last CIP record for quick access
    last_cip_id = fields.Many2one(
        comodel_name='fleet.cip',
        string='Last CIP',
        compute='_compute_last_cip',
        store=False
    )
    
    # Field to store the last CIP time
    last_cip_time = fields.Datetime(
        string='Last CIP Time',
        compute='_compute_last_cip',
        store=False
    )
    
    # One2many relationship with fleet.cip model
    cip_ids = fields.One2many(
        comodel_name='fleet.cip',
        inverse_name='fleet_trip_id',
        string='CIP Records',
        readonly=True,
        help="List of all CIP records for this trip"
    )
    
    def _cip_available(self):
        """Check if CIP functionality is available"""
        return hasattr(self.env['fleet.cip'], '_fields') and 'fleet_trip_id' in self.env['fleet.cip']._fields
    
    @api.depends('cip_ids.state', 'cip_ids.cip_datetime')
    def _compute_last_cip(self):
        """Compute the last CIP record for each trip"""
        if not self._cip_available():
            self.last_cip_id = False
            self.last_cip_time = False
            return
            
        for trip in self:
            try:
                if not trip.cip_ids:
                    trip.last_cip_id = False
                    trip.last_cip_time = False
                    continue
                    
                # Get the most recent completed CIP for this trip
                last_cip = trip.cip_ids.filtered(
                    lambda r: r.state == 'completed'
                ).sorted('cip_datetime', reverse=True)[:1]
                
                if last_cip:
                    trip.last_cip_id = last_cip.id
                    trip.last_cip_time = last_cip.cip_datetime
                else:
                    trip.last_cip_id = False
                    trip.last_cip_time = False
                    
            except Exception as e:
                _logger.error("Error computing last CIP for trip %s: %s", 
                            trip.id, str(e), exc_info=True)
                trip.last_cip_id = False
                trip.last_cip_time = False
    
    def action_view_cip_records(self):
        """Open the list view of CIP records for this trip"""
        self.ensure_one()
        
        if not self._cip_available():
            raise UserError(_(
                'CIP functionality is not available. '
                'Please install the required modules.'
            ))
            
        return {
            'type': 'ir.actions.act_window',
            'name': _('CIP Records'),
            'res_model': 'fleet.cip',
            'view_mode': 'list,form',
            'domain': [('fleet_trip_id', '=', self.id)],
            'context': {
                'default_fleet_trip_id': self.id,
                'search_default_completed': 1,
                'group_by': 'state',
            },
        }
