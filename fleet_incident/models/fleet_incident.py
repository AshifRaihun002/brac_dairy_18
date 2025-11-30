# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError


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
        compute='_compute_incident_count',
        store=True  # It's good practice to store computed counts
    )
    accident_count = fields.Integer(
        string="Accident Count",
        compute='_compute_incident_count',
        store=True  # It's good practice to store computed counts
    )
    # Add a field to link back to the incident that caused this trip's creation
    created_from_incident_id = fields.Many2one(
        'fleet.trip.incident',
        string="Created from Incident",
        copy=False
    )

    # Add a new state for trips that are stopped due to an incident

    @api.depends('incident_ids')
    def _compute_incident_count(self):
        """Calculates the number of incidents linked to this trip."""
        for trip in self:
            trip.incident_count = len(trip.incident_ids.filtered(lambda i: i.type == 'incident'))
            trip.accident_count = len(trip.incident_ids.filtered(lambda i: i.type == 'accident'))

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
            'domain': [('id', 'in', self.incident_ids.ids),('type','=','incident')],
            'context': {'default_trip_id': self.id,'default_type':'incident'},
            'target': 'current',
        }

    def action_view_accidents(self):
        """
        This function is called when the 'Accidents' smart button is clicked.
        It returns an action that displays the list of related accidents.
        """
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Accidents for Trip %s') % self.name,
            'res_model': 'fleet.trip.incident',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.incident_ids.ids),('type','=','accident')],
            'context': {'default_trip_id': self.id,'default_type':'accident'},
            'target': 'current',
        }



    def action_abort_trip(self):
        """ Cancels the trip and releases associated resources due to an incident. """
        self.ensure_one()
        for requisition in self.related_requisition_ids:
            # requisition.trip_id = False
            requisition.sudo().write({'allowed_trip_ids': [(3, self.id)]})
            requisition.sudo().write({'visited_trip_ids': [(3, self.id)]})
            if not requisition.allowed_trip_ids:
                requisition.sudo().write({'state': 'approved'})

            # requisition.state = 'cancel'
        for milk_transfer in self.milk_transfer_ids:
            milk_transfer.trip_id = False

        self.trip_requisition_ids.sudo().unlink()
        self.trip_stops.sudo().unlink()
        self.subroute_id.sudo().unlink()

        self.write({'state': 'aborted'})
        self.milk_transfer_ids = [(5, 0, 0)]
        self.requisition_ids = [(5, 0, 0)]
        self.chilling_center_ids = [(5, 0, 0)]
        self.related_requisition_ids = [(5, 0, 0)]
        self.trip_stops = [(5, 0, 0)]

        # Release resources if they were allocated
        for trip in self:
            trip._create_trip_log('aborted')
            if trip.vehicle_id.state == 'in_trip':
                trip.vehicle_id.write({'state': 'available'})
            if trip.driver_id.driver_status == 'in_trip':
                trip.driver_id.write({'driver_status': 'available'})
            if trip.helper_id.driver_status == 'in_trip':
                trip.helper_id.write({'driver_status': 'available'})


class FLeetVehicle(models.Model):
    _inherit = 'fleet.vehicle'

    incident_ids = fields.One2many(
        'fleet.trip.incident',
        'vehicle_id',
        string="Incidents"
    )
    incident_count = fields.Integer(
        string="Incident Count",
        compute='_compute_incident_count',
        store=True
    )
    accident_count = fields.Integer(
        string="Accident Count",
        compute='_compute_incident_count',
        store=True
    )

    @api.depends('incident_ids')
    def _compute_incident_count(self):
        for vehicle in self:
            vehicle.incident_count = len(vehicle.incident_ids.filtered(lambda i: i.type == 'incident'))
            vehicle.accident_count = len(vehicle.incident_ids.filtered(lambda i: i.type == 'accident'))

    def action_view_incidents(self):
        self.ensure_one()

        return {
            'type': 'ir.actions.act_window',
            'name': _('Incidents for Vehicle %s') % self.name,
            'res_model': 'fleet.trip.incident',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.incident_ids.ids),('type','=','incident')],
            'context': {'default_vehicle_id': self.id},
            'target': 'current',
        }
    def action_view_accidents(self):
        self.ensure_one()

        return {
            'type': 'ir.actions.act_window',
            'name': _('Accidents for Vehicle %s') % self.name,
            'res_model': 'fleet.trip.incident',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.incident_ids.ids),('type','=','accident')],
            'context': {'default_vehicle_id': self.id},
            'target': 'current',
        }


class FleetDriver(models.Model):
    _inherit = 'hr.employee'

    driver_incident_ids = fields.One2many(
        'fleet.trip.incident',
        'driver_id',
        string="Driver Incidents"
    )

    helper_incident_ids = fields.One2many(
        'fleet.trip.incident',
        'helper_id',
        string="Helper Incidents"
    )
    total_incident_count = fields.Integer(
        string="Incident Count",
        compute='_compute_incident_count',
        store=True
    )

    @api.depends('driver_incident_ids', 'helper_incident_ids')
    def _compute_incident_count(self):
        for driver in self:
            driver.total_incident_count = len(driver.driver_incident_ids) + len(driver.helper_incident_ids)

    def _get_all_incidents(self):
        """Helper method to get all trips for an employee, both as driver and helper."""
        self.ensure_one()
        return self.driver_incident_ids | self.helper_incident_ids

    def action_view_incidents(self):
        self.ensure_one()
        all_incidents = self._get_all_incidents()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Incidents for Driver %s') % self.name,
            'res_model': 'fleet.trip.incident',
            'view_mode': 'list,form',
            'domain': [('id', 'in', all_incidents.ids)],
            'context': {'default_driver_id': self.id},
            'target': 'current',
        }


class FleetTripIncident(models.Model):
    """
    Manages unforeseen incidents that occur during a fleet trip.
    This creates a formal log for tracking, managing, and resolving incidents.
    """
    _name = 'fleet.trip.incident'
    _description = 'Fleet Trip Incident'
    # Inheriting mail.thread adds the chatter for logging updates and communication
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'reported_time desc'

    # --- Core Fields ---
    name = fields.Char(
        string="Incident ID",
        tracking=True,
        copy=False,
        default=lambda self: _('New')
    )
    trip_id = fields.Many2one(
        'fleet.trip',
        string="Trip",
        tracking=True,
        ondelete='cascade',
        help="The active trip during which the incident occurred."
    )
    # Related fields are automatically populated from the selected trip
    vehicle_id = fields.Many2one(
        related='trip_id.vehicle_id',
        string="Vehicle",
        tracking=True,
        store=True,
    )

    type = fields.Selection(
        [
            ('accident', 'Accident'),
            ('incident', 'Incident'),
        ],
        string="Incident",
        required=True,
        tracking=True
    )
    accident_type = fields.Selection(
        [
            ('fatal', 'Fatal'),
            ('major', 'Major'),
            ('minor', 'Minor'),
        ],
        string="Accident Type",
        tracking=True,
        help="Specify if the incident was fatal or non-fatal."
    )

    incident_type = fields.Selection(
        [
            ('major', 'Major'),
            ('minor', 'Minor'),
        ],
        string="Incident Type",
        tracking=True,
        help="Specify the type of incident if it's not an accident."
    )

    backup_trip_id = fields.Many2one(
        'fleet.trip',
        string="Backup Trip",
        tracking=True,
        store=True
    )
    backup_vehicle_id = fields.Many2one(
        'fleet.vehicle',
        string="Backup Vehicle",
        tracking=True,
        store=True
    )
    driver_id = fields.Many2one(
        related='trip_id.driver_id',
        string="Driver",
        tracking=True,
        store=True,
    )

    helper_id = fields.Many2one(
        related='trip_id.helper_id',
        string="Helper",
        tracking=True,
        store=True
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
    # incident_type = fields.Selection(
    #     [
    #         ('accident', 'Accident'),
    #         ('breakdown', 'Mechanical Breakdown'),
    #         ('tire', 'Tire Issue'),
    #         ('delay', 'Delay'),
    #         ('traffic_violation', 'Traffic Violation'),
    #     ],
    #     string="Incident Type",
    #     required=True,
    #     tracking=True
    # )

    reason = fields.Text(
        string="Reason",
        tracking=True
    )
    investigated_reason = fields.Text(
        string="Investigated Reason",
        tracking=True
    )
    reported_time = fields.Datetime(
        string="Reported Time",
        tracking=True,
        default=fields.Datetime.now,
        help="Automatically set to the time of creation."
    )
    location = fields.Char(
        string="Location",
        tracking=True,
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
        default='low',
        tracking=True,
        help="The assessed severity level of the incident."
    )
    description = fields.Text(
        string="Description",
        tracking=True,
        help="A detailed description of what happened."
    )

    # --- Resolution Fields ---
    action_taken = fields.Text(
        string="Resolution Summary",
        tracking=True,
        help="A final summary of the resolution steps taken."
    )
    resolution_date = fields.Datetime(
        string="Resolution Date",
        tracking=True,
        help="The date and time the incident was marked as 'Resolved'."
    )

    # --- Sequence Generation ---
    @api.model_create_multi
    def create(self, val_list):
        """
        Overrides the create method to generate a unique incident ID from a sequence.
        """
        for vals in val_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('fleet.incident') or _('New')
        result = super(FleetTripIncident, self).create(val_list)
        return result

    # --- Workflow Actions ---
    def action_start_progress(self):
        """
        Sets the incident status to 'In Progress'.
        """
        for record in self:
            record.write({'state': 'in_progress'})

    def action_soft_resolve(self):
        """
        Sets the incident status to 'Resolved'.
        """
        for record in self:
            record.write({'state': 'resolved'})

    def action_resolve_incident_wizard(self):
        """
        Opens the resolution wizard to handle the incident.
        """
        self.ensure_one()
        if not self.trip_id:
            raise UserError(_("This incident is not linked to any trip."))

        # Pass the available requisitions from the trip to the wizard
        all_requisitions = self.trip_id.related_requisition_ids
        available_requisitions = all_requisitions

        return {
            'type': 'ir.actions.act_window',
            'name': _('Resolve Incident'),
            'res_model': 'fleet.incident.resolve.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_incident_id': self.id,
                'default_original_trip_id': self.trip_id.id,
                'default_requisition_to_release_ids': [(6, 0, available_requisitions.ids)],
            }
        }
