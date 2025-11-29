from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    route_id = fields.Many2one('fleet.route', string='Route')
    base_route_id = fields.Many2one('fleet.route', string='Base Route')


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
    sequence = fields.Integer(string='Sequence', default=1)

    # CHANGED: This now links to res.company and uses a domain to filter
    # for only those companies marked as chilling centers.
    # chilling_center_id = fields.Many2one(
    #     'res.company',
    #     string='Chilling Center',
    #     required=True,
    #     domain="[('is_chilling_center', '=', True)]"
    # )
    from_company_id = fields.Many2one(
        'res.company',
        string='From Location',
    )
    to_company_id = fields.Many2one('res.company',
                                    string='To Location')

    distance_covered = fields.Float(string='Distance from Previous (KM)')
    time_elapsed = fields.Float(string='Time from Previous (Hrs)')
    _sql_constraints = [
        ('positive_distance', 'CHECK(distance_covered >= 0)', 'Distance must be non-negative.'),
        ('positive_duration', 'CHECK(time_elapsed >= 0)', 'Duration must be non-negative.'),
    ]

    @api.constrains('from_company_id', 'to_company_id')
    def _check_from_to_not_same(self):
        """Prevents a stop from starting and ending at the same location."""
        for stop in self:
            if stop.from_company_id and stop.to_company_id and stop.from_company_id == stop.to_company_id:
                raise ValidationError(_("The 'From' and 'To' locations for a leg cannot be the same."))


class FleetRoute(models.Model):
    """
    Defines a standard route for vehicles, composed of an ordered list of stops.
    This version is adapted to use res.company as the source for chilling centers.
    """
    _name = 'fleet.route'
    _description = 'Fleet Route'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_names_search = ['route_name', 'name','code']



    route_name = fields.Char(string='Route Name', tracking=True)
    name = fields.Char(string='Route ID', copy=False,
                       default=lambda self: _("New"))
    default_vehicle_id = fields.Many2one('fleet.vehicle', string='Default Vehicle')
    default_bdfp_driver_id = fields.Many2one('hr.employee', string='Driver',related='default_vehicle_id.bdfp_driver_id')
    default_helper_id = fields.Many2one('hr.employee', string='Helper',related='default_vehicle_id.helper_id')
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                company = self.env['res.company'].sudo().browse(vals.get('company_id')) or self.env.company
                prefix = ''.join(word[0] for word in company.name.split() if word).upper()
                seq = self.env['ir.sequence'].next_by_code('fleet.route') or '00001'
                vals['name'] = f"ROUTE-{prefix}-{seq}"
            return super().create(vals_list)

    code = fields.Char(string='Route Code', copy=False)
    active = fields.Boolean(default=False,readonly=True)
    route_type = fields.Selection([
        ('inward', 'Inward'),
        ('outward', 'Outward'),
    ], string='Route Type', default='inward')

    stop_ids = fields.One2many('fleet.route.stop', 'route_id', string='Stops')
    chilling_center_ids = fields.One2many('res.company', 'route_id', string='Chilling Centers',compute='_compute_involved_locations')

    # No change needed here. The compute method correctly gets the res.partner
    # record associated with the res.company record from the stop.
    start_location_id = fields.Many2one(
        'res.company', string='Start Location',
        store=True)
    end_location_id = fields.Many2one(
        'res.company', string='End Location',
        store=True)

    total_distance = fields.Float(
        string='Total Distance (KM)', store=True, tracking=True,compute='_compute_route_details')
    total_estimated_time = fields.Float(
        string='Total Estimated Time (Hrs)', store=True, tracking=True,compute='_compute_route_details')

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company
    )

    _sql_constraints = [
        ('name_company_unique', 'UNIQUE(name, company_id)', 'The Route ID must be unique per company!')
    ]

    # @api.constrains('start_location_id','end_location_id')
    # def _check_start_end_location(self):
    #     for route in self:
    #         if route.start_location_id and not route.start_location_id.is_factory:
    #             raise ValidationError(_("The Start Location must be a Factory."))
    #         if route.end_location_id and not route.end_location_id.is_factory:
    #             raise ValidationError(_("The End Location must be a Factory."))
    @api.depends('name','code')
    def _compute_display_name(self):
        for record in self:
            name_parts = [record.route_name or '']
            if record.name:
                name_parts.append(f"({record.name})")
            if record.code:
                name_parts.append(f"-[{record.code}]")
            record.display_name = ' '.join(name_parts)

    @api.depends('stop_ids')
    def _compute_involved_locations(self):
        """
        Gathers all unique companies from the route's stops.
        This provides a complete list of all locations visited on the route.
        """
        for route in self:
            if route.route_type == 'inward':
                from_ids = route.stop_ids.mapped('from_company_id')
                to_ids = route.stop_ids.mapped('to_company_id')
                # Using a set union automatically handles duplicates
                all_companies = from_ids | to_ids
                if route.active:
                    for cc in all_companies:
                        cc.route_id = route.id
                ccs = all_companies.filtered(lambda x: x.is_chilling_center)
                route.chilling_center_ids = [(6, 0, ccs.ids)]

    def action_confirm(self):
        for route in self:
            route.active = True
            sorted_stops = route.stop_ids.sorted('sequence')
            if sorted_stops[0].from_company_id and not sorted_stops[0].from_company_id.is_factory:
                raise ValidationError(_("The Start Location must be a Factory."))
            if sorted_stops[-1].to_company_id and not sorted_stops[-1].to_company_id.is_factory:
                raise ValidationError(_("The End Location must be a Factory."))

    @api.depends('stop_ids.sequence', 'stop_ids.distance_covered', 'stop_ids.time_elapsed')
    def _compute_route_details(self):
        """
        ENHANCED: Efficiently computes all route details in one pass.
        Calculates start/end locations and totals for distance and time.
        """
        for route in self:
            if route.stop_ids:
                # Sorting once for all calculations is more efficient
                sorted_stops = route.stop_ids.sorted('sequence')
                # if sorted_stops[0].from_company_id and not sorted_stops[0].from_company_id.is_factory:
                #     raise ValidationError(_("The Start Location must be a Factory."))
                # if sorted_stops[-1].to_company_id and not sorted_stops[-1].to_company_id.is_factory:
                #     raise ValidationError(_("The End Location must be a Factory."))
                route.start_location_id = sorted_stops[0].from_company_id
                route.end_location_id = sorted_stops[-1].to_company_id
                # .mapped() is an efficient way to get a list of values
                route.total_distance = sum(sorted_stops.mapped('distance_covered'))
                route.total_estimated_time = sum(sorted_stops.mapped('time_elapsed'))
            else:
                # Set default values if there are no stops
                route.start_location_id = False
                route.end_location_id = False
                route.total_distance = 0.0
                route.total_estimated_time = 0.0

    @api.constrains('stop_ids')
    def _check_route_validity(self):
        """
        ENHANCED: Ensures the route is valid.
        1. A route must have at least one leg.
        2. The sequence of legs must be continuous (end of leg N is start of leg N+1).
        """
        for route in self:
            if not route.stop_ids:
                raise ValidationError(_("A route must have at least one leg (a start and an end)."))

            # Check for continuity
            sorted_stops = route.stop_ids.sorted('sequence')
            # Iterate up to the second-to-last stop
            for i in range(len(sorted_stops) - 1):
                current_stop = sorted_stops[i]
                next_stop = sorted_stops[i + 1]
                if current_stop.to_company_id != next_stop.from_company_id:
                    raise ValidationError(_(
                        "The route is not continuous. The destination of leg with sequence %(seq1)d (%(loc1)s) does not match the start of leg with sequence %(seq2)d (%(loc2)s).",
                        seq1=current_stop.sequence,
                        loc1=current_stop.to_company_id.name,
                        seq2=next_stop.sequence,
                        loc2=next_stop.from_company_id.name
                    ))