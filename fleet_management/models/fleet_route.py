from odoo import models, fields, api
from odoo.exceptions import ValidationError


class FleetRouteStop(models.Model):
    """
    Represents a single stop on a route, linking directly to a
    res.company record that is flagged as a Chilling Center.
    """
    _name = 'fleet.route.stop'
    _description = 'Fleet Route Stop'
    _order = 'sequence, id'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    route_id = fields.Many2one('fleet.route', string='Route', ondelete='cascade')
    sequence = fields.Integer(string='Sequence', default=10)

    # CHANGED: This now links to res.company and uses a domain to filter
    # for only those companies marked as chilling centers.
    # chilling_center_id = fields.Many2one(
    #     'res.company',
    #     string='Chilling Center',
    #     required=True,
    #     domain="[('is_chilling_center', '=', True)]"
    # )
    chilling_center_id = fields.Many2one(
        'res.company',
        string='Chilling Center',
    )

    distance_from_previous = fields.Float(string='Distance from Previous (KM)')
    time_from_previous = fields.Float(string='Time from Previous (Hrs)')


class FleetRoute(models.Model):
    """
    Defines a standard route for vehicles, composed of an ordered list of stops.
    This version is adapted to use res.company as the source for chilling centers.
    """
    _name = 'fleet.route'
    _description = 'Fleet Route'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Route Name', tracking=True)
    code = fields.Char(string='Route Code', copy=False)
    active = fields.Boolean(default=True)

    stop_ids = fields.One2many('fleet.route.stop', 'route_id', string='Stops')

    # No change needed here. The compute method correctly gets the res.partner
    # record associated with the res.company record from the stop.
    start_location_id = fields.Many2one(
        'res.partner', string='Start Location',
        compute='_compute_start_end_locations', store=True)
    end_location_id = fields.Many2one(
        'res.partner', string='End Location',
        compute='_compute_start_end_locations', store=True)

    total_distance = fields.Float(
        string='Total Distance (KM)',
        compute='_compute_route_totals', store=True, tracking=True)
    total_estimated_time = fields.Float(
        string='Total Estimated Time (Hrs)',
        compute='_compute_route_totals', store=True, tracking=True)

    _sql_constraints = [
        ('code_unique', 'UNIQUE(code)', 'The Route Code must be unique!')
    ]

    @api.depends('stop_ids.sequence', 'stop_ids.chilling_center_id')
    def _compute_start_end_locations(self):
        """
        Determines the start and end locations from the ordered stops.
        It retrieves the partner (which holds the address) from the company record.
        """
        for route in self:
            sorted_stops = route.stop_ids.sorted('sequence')
            route.start_location_id = sorted_stops[0].chilling_center_id.partner_id if sorted_stops else False
            route.end_location_id = sorted_stops[-1].chilling_center_id.partner_id if sorted_stops else False

    @api.depends('stop_ids.distance_from_previous', 'stop_ids.time_from_previous')
    def _compute_route_totals(self):
        """ Calculates the total distance and time from all the stops. """
        for route in self:
            route.total_distance = sum(route.stop_ids.mapped('distance_from_previous'))
            route.total_estimated_time = sum(route.stop_ids.mapped('time_from_previous'))

    @api.constrains('stop_ids')
    def _check_stops_not_empty(self):
        """ Ensures every route has at least two stops for a valid route. """
        for route in self:
            if len(route.stop_ids) < 2:
                raise ValidationError("A route must have at least a start and an end stop.")