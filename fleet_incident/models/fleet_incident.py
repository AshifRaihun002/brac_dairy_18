# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class FleetTrip(models.Model):
    _inherit = 'fleet.trip'

    # --- New fields for Incident integration ---
    incident_ids = fields.One2many(
        'fleet.trip.incident',
        'trip_id',
        string="Incidents"
    )
    incident_count = fields.Integer(
        string="Incident Count",
        compute='_compute_incident_count'
    )

    def _compute_incident_count(self):
        """Calculates the number of incidents linked to this trip."""
        for trip in self:
            trip.incident_count = len(trip.incident_ids)

    def action_view_incidents(self):
        """
        This function is called when the 'Incidents' smart button is clicked.
        It returns an action that displays the list of related incidents.
        """
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Incidents for Trip %s') % self.name,
            'res_model': 'fleet.trip.incident',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.incident_ids.ids)],
            'context': {'default_trip_id': self.id},  # Pre-fill trip on new record
            'target': 'current',
        }


class FleetTripIncident(models.Model):
    """
    Manages unforeseen incidents that occur during a fleet trip.
    This creates a formal log for tracking, managing, and resolving incidents.
    """
    _name = 'fleet.incident'
    _description = 'Fleet Trip Incident'
    # Inheriting mail.thread adds the chatter for logging updates and communication
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'reported_time desc'

    # --- Core Fields ---
    name = fields.Char(
        string="Incident ID",
        readonly=True,
        required=True,
        copy=False,
        default=lambda self: _('New')
    )
    trip_id = fields.Many2one(
        'fleet.trip',
        string="Trip",
        required=True,
        ondelete='cascade',
        help="The active trip during which the incident occurred."
    )
    # Related fields are automatically populated from the selected trip
    vehicle_id = fields.Many2one(
        related='trip_id.vehicle_id',
        string="Vehicle",
        store=True,
        readonly=True
    )
    driver_id = fields.Many2one(
        related='trip_id.driver_id',
        string="Driver",
        store=True,
        readonly=True
    )
    state = fields.Selection(
        [
            ('reported', 'Reported'),
            ('in_progress', 'In Progress'),
            ('resolved', 'Resolved'),
        ],
        string="Status",
        default='reported',
        tracking=True,  # Automatically logs status changes in the chatter
        help="The current status of the incident."
    )

    # --- Incident Details ---
    incident_type = fields.Selection(
        [
            ('accident', 'Accident'),
            ('breakdown', 'Mechanical Breakdown'),
            ('tire', 'Tire Issue'),
            ('delay', 'Delay'),
            ('traffic_violation', 'Traffic Violation'),
        ],
        string="Incident Type",
        required=True,
        tracking=True
    )
    reported_time = fields.Datetime(
        string="Reported Time",
        default=fields.Datetime.now,
        readonly=True,
        help="Automatically set to the time of creation."
    )
    location = fields.Char(
        string="Location",
        help="Specific address or GPS coordinates where the incident occurred."
    )
    severity = fields.Selection(
        [
            ('low', 'Low'),
            ('medium', 'Medium'),
            ('high', 'High'),
            ('critical', 'Critical'),
        ],
        string="Severity",
        tracking=True,
        help="The assessed severity level of the incident."
    )
    description = fields.Text(
        string="Description",
        required=True,
        help="A detailed description of what happened."
    )

    # --- Resolution Fields ---
    action_taken = fields.Text(
        string="Resolution Summary",
        help="A final summary of the resolution steps taken."
    )
    resolution_date = fields.Datetime(
        string="Resolution Date",
        readonly=True,
        help="The date and time the incident was marked as 'Resolved'."
    )

    # --- Sequence Generation ---
    @api.model
    def create(self, vals):
        """
        Overrides the create method to generate a unique incident ID from a sequence.
        """
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('fleet.trip.incident') or _('New')
        result = super(FleetTripIncident, self).create(vals)
        return result

    # --- Workflow Actions ---
    def action_start_progress(self):
        """
        Sets the incident status to 'In Progress'.
        """
        for record in self:
            record.write({'state': 'in_progress'})

    def action_resolve(self):
        """
        Marks the incident as 'Resolved' and sets the resolution date.
        """
        for record in self:
            record.write({
                'state': 'resolved',
                'resolution_date': fields.Datetime.now()
            })
