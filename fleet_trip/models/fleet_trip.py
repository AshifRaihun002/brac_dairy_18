from email.policy import default

from odoo import models, fields, api, _
from odoo.exceptions import UserError


# class ResCompany(models.Model):
#     _inherit = 'res.company'
#
#     trip_id = fields.Many2one('fleet.route', string='Route')


class TripAllowanceLine(models.Model):
    """
    Child model for allowance "slabs".
    Defines the rate for a specific distance range.
    """
    _name = 'trip.allowance.line'
    _description = 'Trip Allowance Slab Line'
    _order = 'distance_from'  # Always show slabs in order

    allowance_id = fields.Many2one('trip.allowance', string='Allowance')
    distance_from = fields.Float(string='Distance From (km)')

    distance_to = fields.Float(
        string='Distance To (km)',
        help="The end of the range. Set to 0 for 'and above'.")

    driver_allowance_per_km = fields.Float(
        string='Driver Allowance per km',
        required=True)
    helper_allowance_per_km = fields.Float(
        string='Helper Allowance per km',
        required=True)


class TripAllowance(models.Model):
    _name = 'trip.allowance'
    _description = 'Trip Allowance'
    _rec_name = 'name'

    _sql_constraints = [
        ('name_unique', 'unique(name)', 'The name must be unique!')
    ]
    name = fields.Char(string='Name')
    is_active = fields.Boolean(string='Is Active', default=True)
    is_default = fields.Boolean(string='Is Default', default=False)
    line_ids = fields.One2many('trip.allowance.line', 'allowance_id', string='Allowance Lines')

    # trip_id = fields.Many2one('fleet.trip', string='Trip')
    @api.constrains('is_default')
    def _check_default(self):
        for policy in self:
            if policy.is_default:
                other_active = self.search([('is_default', '=', True), ('id', '!=', policy.id)])
                if other_active:
                    raise UserError(_("Only one allowance can be set as default."))

    @api.constrains('line_ids')
    def _check_slab_overlap(self):
        """
        Ensures that no two distance slabs overlap and that
        'Distance From' is always less than 'Distance To'.
        """
        for policy in self:
            # Sort lines by starting distance
            lines = policy.line_ids.sorted('distance_from')
            last_distance_to = -1.0  # Start at -1 to allow 0

            for line in lines:
                # 1. Check if 'From' is >= 'To' (unless 'To' is 0, which means "infinity")
                if line.distance_to != 0 and line.distance_from >= line.distance_to:
                    raise UserError(_(
                        "Slab error: 'Distance From' (%s) must be less than 'Distance To' (%s).",
                        line.distance_from, line.distance_to
                    ))

                # 2. Check for overlap with the previous line
                if line.distance_from < last_distance_to:
                    raise UserError(_(
                        "Distance slabs cannot overlap. The slab starting at %s km overlaps with the previous slab (which ends at %s km).",
                        line.distance_from, last_distance_to
                    ))

                # Update the end-point for the next check
                # Use 'infinity' if distance_to is 0
                last_distance_to = line.distance_to if line.distance_to > 0 else float('inf')


class TripRequisitionLine(models.Model):
    _name = 'trip.requisition.line'
    _description = 'Trip Requisition Line'
    trip_sequence = fields.Char(string='Trip Sequence', default=1)
    trip_id = fields.Many2one('fleet.trip', string='Trip', readonly=True)
    requisition_id = fields.Many2one('milk.tanker.requisition', string='Requisition',
                                     )
    company_id = fields.Many2one('res.company', string='Center')
    region_id = fields.Many2one('region.region', string='Region', related='requisition_id.region_id')
    area_id = fields.Many2one('area.area', string='Area', related='requisition_id.area_id')
    route_id = fields.Many2one('fleet.route', string='Route', related='requisition_id.route_id', store=True)
    quantity = fields.Float(string='Quantity (Lts)', related='requisition_id.quantity')
    # area_id = fields.Many2one('res.company', string='Area', related='company_id.area_id')
    # region_id = fields.Many2one('res.company', string='Region', related='company_id.region_id')


class TransportRequisition(models.Model):
    _inherit = 'milk.tanker.requisition'
    _description = 'Transport Requisition'

    _rec_names_search = ['name', 'route_id.code']

    @api.depends('name', 'route_id.code')
    def _compute_display_name(self):
        for record in self:
            name_parts = [record.name or '']
            if record.route_id.code:
                name_parts.append(f"[{record.route_id.code}]")
            record.display_name = ' '.join(name_parts)

    state = fields.Selection(selection_add=[('trip_created', 'Trip Created'), ('trip_confirmed', 'Trip Confirmed')])

    route_id = fields.Many2one('fleet.route', string='Route')
    # area_id = fields.Many2one('res.company', string='Area', related='company_id.area_id')
    # region_id = fields.Many2one('res.company', string='Region', related='company_id.region_id')

    tanker_allocated = fields.Boolean(string="Tanker Allocated", default=False)

    allowed_trip_ids = fields.Many2many('fleet.trip', string='Allowed Trips')
    visited_trip_ids = fields.Many2many('fleet.trip', 'req_visited_trip_rel', string='Visited Trips')



    # in your models/milk_tanker_requisition.py

    def action_create_trip_from_selection(self):
        """
                UPDATED: Server action method to open a wizard to create one or more draft trips.
                """
        if not self:
            raise UserError(_("No requisitions selected."))

        # --- Validation ---
        if any(self.env['trip.requisition.line'].sudo().search(
                [('requisition_id', 'in', self.ids), ('trip_id.state', 'not in', ('aborted', 'cancelled'))], limit=1)):
            raise UserError(_("One or more selected requisitions are already assigned to an active trip."))

        if any(self.filtered(lambda x: x.state not in ('approved', 'confirmed')).mapped('state')):
            raise UserError(
                _("All selected requisitions must be in an 'Approved' or 'Confirmed' state to create a trip."))

        # --- Open Wizard ---
        # We build a new context to explicitly pass the selected IDs
        ctx = {
            # This is the standard key your default_get method looks for
            'active_ids': self.ids,
            'active_model': 'milk.tanker.requisition',

            # This is a more direct way to set the default value of the field
            'default_requisition_ids': [(6, 0, self.ids)],
        }

        return {
            'type': 'ir.actions.act_window',
            'name': _('Create Trips'),
            'res_model': 'create.trips.wizard',
            'view_mode': 'form',
            'target': 'new',
            # Pass the new context we just built
            'context': ctx,
        }

    def action_create_trip_from_selection_old(self):
        """
        UPDATED: Server action method to create draft trips.
        This version creates 'trip.requisition.line' records to link
        the requisitions to the new trip.
        """
        if not self:
            raise UserError(_("No requisitions selected."))

        # --- Validation ---
        if any(self.env['trip.requisition.line'].sudo().search(
                [('requisition_id', 'in', self.ids), ('trip_id.state', 'not in', ('aborted', 'cancelled'))], limit=1)):
            raise UserError(_("One or more selected requisitions are already assigned to a trip."))
        if any(self.filtered(lambda x: x.state not in ('approved', 'confirmed')).mapped('state')):
            raise UserError(_("All selected requisitions must be approved state to create a trip."))
        # if any(not req.route_id for req in self):
        #     raise UserError(_("All selected requisitions must have a route assigned to create a trip."))

        # --- Group requisitions by route ---

        new_trips_created = []
        unique_routes = self.mapped('route_id')
        trip_lines_vals = [(0, 0, {'requisition_id': req_id}) for req_id in self.ids]
        trip_vals = {
            'trip_requisition_ids': trip_lines_vals,
            'state': 'draft',
            'route_ids': [(6, 0, unique_routes.ids)],
        }
        # if not unique_routes:
        #     raise UserError(_("No routes selected."))
        if unique_routes:
            # trip_vals['start_location_id'] = unique_routes[0].start_location_id.id if unique_routes[
            #     0].start_location_id else False
            trip_vals['start_location_id'] = self.env.user.company_id.id
            # trip_vals['ending_location_id'] = unique_routes[0].end_location_id.id if unique_routes[
            #     0].end_location_id else False
            trip_vals['ending_location_id'] = self.env.user.company_id.id
            trip_vals['vehicle_id'] = unique_routes[0].default_vehicle_id.id if unique_routes[
                0].default_vehicle_id else False
            trip_vals['driver_id'] = unique_routes[0].default_bdfp_driver_id.id if unique_routes[
                0].default_bdfp_driver_id else False

        trip = self.env['fleet.trip'].create(trip_vals)
        self.write({'trip_id': trip.id})
        new_trips_created.append(trip.id)
        if not new_trips_created:
            raise UserError(_("No trips were created."))

        # Make sure the action xml_id is correct

        action = self.env['ir.actions.act_window']._for_xml_id('fleet_trip.action_fleet_trip')

        if len(new_trips_created) == 1:
            action.update({
                'view_mode': 'form',
                'res_id': new_trips_created[0],
                'views': [(False, 'form')],
            })
        else:
            action.update({
                'view_mode': 'list,form',
                'domain': [('id', 'in', new_trips_created)],
            })
        return action


class FleetTripStop(models.Model):
    _name = 'fleet.trip.stop'
    _description = 'Fleet Trip Stop'

    trip_id = fields.Many2one('fleet.trip', string='Trip')
    from_company_id = fields.Many2one('res.company', string='Starting Point')
    to_company_id = fields.Many2one('res.company', string='Ending Point')
    distance_covered = fields.Float(string='Distance Covered')
    time_elapsed = fields.Float(string='Time Elapsed')
    is_visited = fields.Boolean(string='Is Visited')
    route_id = fields.Many2one('fleet.route', string='Route', related='to_company_id.route_id')
    area_id = fields.Many2one('area.area', string='Area', related='to_company_id.area_id')
    region_id = fields.Many2one('region.region', string='Region', related='to_company_id.region_id')


class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'

    trip_ids = fields.One2many('fleet.trip', 'vehicle_id', string='Trips')
    fuel_consumption_ids = fields.One2many('fuel.consumption', 'vehicle_id', string='Fuel Consumption')
    consumption_count = fields.Integer(string='Consumption Count', compute='_compute_consumption_count')
    trip_count = fields.Integer(string='Trip Count', compute='_compute_trip_count')

    @api.depends('trip_ids')
    def _compute_trip_count(self):
        for record in self:
            record.trip_count = len(record.trip_ids)

    def action_view_trip(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Trips'),
            'res_model': 'fleet.trip',
            'view_mode': 'list,form',
            'domain': [('vehicle_id', '=', self.id)],
            'context': {'default_vehicle_id': self.id}
        }

    @api.depends('fuel_consumption_ids')
    def _compute_consumption_count(self):
        for record in self:
            record.consumption_count = len(record.fuel_consumption_ids)

    def action_view_fuel_consumption(self):
        """
        This method is called by the smart button to show all fuel consumption.
        """
        self.ensure_one()

        return {
            'name': _('Fuel Consumption'),
            'type': 'ir.actions.act_window',
            'res_model': 'fuel.consumption',
            'view_mode': 'list,form',
            'domain': [('vehicle_id', '=', self.id)],
            'context': {'default_vehicle_id': self.id}
        }


class FuelPump(models.Model):
    _name = 'fuel.pump'
    _description = 'Fuel Pump'

    name = fields.Char(string='Name', required=True)
    location = fields.Char(string='Location', required=True)
    # company_id = fields.Many2one('res.company', string='Company', required=True)
    # fuel_type = fields.Selection([('petrol', 'Petrol'), ('diesel', 'Diesel')], string='Fuel Type', required=True)
    # latitude = fields.Float(string='Latitude')
    # longitude = fields.Float(string='Longitude')


class FuelConsumption(models.Model):
    _name = 'fuel.consumption'
    _description = 'Fuel Consumption'
    _order = 'id desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Name', default='New')
    trip_id = fields.Many2one('fleet.trip', string='Trip', tracking=True)
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle', related='trip_id.vehicle_id', tracking=True)
    driver_id = fields.Many2one('hr.employee', string='Driver', related='trip_id.driver_id', tracking=True)
    distance_covered = fields.Float(string='Distance Covered (KM)', related='trip_id.distance_covered')
    run_fuel_cons = fields.Float(string='Run Fuel Consumption (Lt)', tracking=True)
    ac_fuel_cons = fields.Float(string='AC Fuel Consumption (Lt)', tracking=True)
    total_fuel_cons = fields.Float(string='Total Fuel Consumption (Lt)', compute='_compute_total_fuel_cons')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('fuel.consumption') or 'New'

        return super(FuelConsumption, self).create(vals_list)

    @api.depends('run_fuel_cons', 'ac_fuel_cons')
    def _compute_total_fuel_cons(self):
        for record in self:
            record.total_fuel_cons = record.run_fuel_cons + record.ac_fuel_cons

    credit_fuel_taken = fields.Float(string='Credit Fuel Taken (Lt)', compute='_compute_credit_fuel_taken', store=True,
                                     tracking=True)
    cash_fuel_taken = fields.Float(string='Cash Fuel Taken (Lt)', compute='_compute_credit_fuel_taken', store=True,
                                   tracking=True)

    @api.depends('fuel_consumption_lines.credit_fuel_taken', 'fuel_consumption_lines.cash_fuel_taken')
    def _compute_credit_fuel_taken(self):
        for record in self:
            record.credit_fuel_taken = sum(record.fuel_consumption_lines.mapped('credit_fuel_taken'))
            record.cash_fuel_taken = sum(record.fuel_consumption_lines.mapped('cash_fuel_taken'))

    fuel_consumption_lines = fields.One2many(
        'fuel.consumption.line', 'fuel_consumption_id', string='Fuel Consumption Lines')

    fuel_price = fields.Float(string='Fuel Price (tk/Lt)',
                              default=lambda self: self.env['ir.config_parameter'].sudo().get_param(
                                  'fleet_trip.fuel_price', 102.0), tracking=True)
    total_fuel_taken = fields.Float(string='Total Fuel Taken (Lt)', compute='_compute_total_fuel_taken')
    total_fuel_taken_tk = fields.Float(string='Total Fuel Taken (tk)', compute='_compute_total_fuel_taken')

    @api.depends('credit_fuel_taken', 'cash_fuel_taken', 'fuel_price')
    def _compute_total_fuel_taken(self):
        for record in self:
            record.total_fuel_taken = record.credit_fuel_taken + record.cash_fuel_taken
            fuel_price = record.fuel_price
            record.total_fuel_taken_tk = record.total_fuel_taken * fuel_price

    fuel_balance = fields.Float(string='Fuel Balance', compute='_compute_fuel_balance')

    @api.depends('total_fuel_taken', 'total_fuel_cons')
    def _compute_fuel_balance(self):
        for record in self:
            record.fuel_balance = record.total_fuel_taken - record.total_fuel_cons


class FuelConsumptionLine(models.Model):
    _name = 'fuel.consumption.line'
    _description = 'Fuel Consumption Line'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    fuel_consumption_id = fields.Many2one('fuel.consumption', string='Fuel Consumption', ondelete='cascade')
    fuel_pump_id = fields.Many2one('fuel.pump', string='Fuel Pump')
    fuel_pump_location = fields.Char(string='Fuel Pump Location', related='fuel_pump_id.location', store=True,
                                     readonly=False)

    # @api.depends('fuel_pump_id')
    # def _compute_fuel_pump_location(self):
    #     for rec in self:
    #         rec.fuel_pump_location = rec.fuel_pump_id.location if rec.fuel_pump_id else ''

    consumption_type = fields.Selection([
        ('credit', 'Credit'),
        ('cash', 'Cash'),
    ], string='Consumption Type', default='credit')
    credit_fuel_taken = fields.Float(string='Credit Fuel Taken (Lt)')
    cash_fuel_taken = fields.Float(string='Cash Fuel Taken (Lt)')


class ChangeVehicleDriver(models.Model):
    _name = 'change.vehicle.driver'
    _description = 'Change Vehicle Driver'
    state = fields.Selection([('draft', 'Draft'), ('done', 'Done')], default='draft')
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle')
    driver_id = fields.Many2one('hr.employee', string='Driver',
                                domain=[('is_driver_helper', '=', True), ('driver_designation', '=', 'driver'),
                                        ('driver_status', '=', 'available')])
    helper_id = fields.Many2one('hr.employee', string='Helper',
                                domain=[('is_driver_helper', '=', True), ('driver_designation', '=', 'helper'),
                                        ('driver_status', '=', 'available')])
    trip_id = fields.Many2one('fleet.trip', string='Trip', required=True)
    reason = fields.Text(string='Reason', required=True)
    update_log = fields.Many2one('fleet.vehicle.log', String='Update Log', readonly=True)

    def update_trip(self):
        self.ensure_one()
        if self.driver_id:
            self.trip_id.driver_id = self.driver_id
        if self.helper_id:
            self.trip_id.helper_id = self.helper_id
        if self.vehicle_id:
            self.trip_id.vehicle_id = self.vehicle_id
        company_id = self.env.company.id
        self.update_log = self.env['fleet.vehicle.log'].sudo().create({
            'trip_id': self.trip_id.id,
            'event_type': 'other',
            'timestamp': fields.Datetime.now(),
            'location_id': company_id,
            'remarks': f"Change of Driver: {self.driver_id.name or 'N/A'}, Helper: {self.helper_id.name or 'N/A'}, Vehicle: {self.vehicle_id.name or 'N/A'}, Reason: {self.reason}"
        })
        self.state = 'done'


class FleetTrip(models.Model):
    _name = 'fleet.trip'
    _description = 'Fleet Trip'
    _order = 'id desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_names_search = ['name', 'vehicle_id.name', 'vehicle_id.vehicle_code']

    change_vehicle_driver_ids = fields.One2many('change.vehicle.driver', 'trip_id', string='Change Vehicle Driver')
    change_vehicle_driver_count = fields.Integer(compute='_compute_change_vehicle_driver_count')

    @api.depends('change_vehicle_driver_ids')
    def _compute_change_vehicle_driver_count(self):
        for record in self:
            record.change_vehicle_driver_count = len(record.change_vehicle_driver_ids)

    def change_vehicle_driver(self):
        self.ensure_one()
        return {
            'name': 'Change Vehicle Driver',
            'type': 'ir.actions.act_window',
            'res_model': 'change.vehicle.driver',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_trip_id': self.id},
        }

    def action_view_change_vehicle_driver(self):
        self.ensure_one()
        return {
            'name': 'Change Vehicle Driver',
            'type': 'ir.actions.act_window',
            'res_model': 'change.vehicle.driver',
            'view_mode': 'list,form',
            'domain': [('trip_id', '=', self.id)],
            'context': {
                'default_trip_id': self.id,
            }
        }

    # CIP Related Fields
    cip_count = fields.Integer('CIP Count', compute='_compute_cip_count')
    last_cip_time = fields.Datetime('Last CIP Time', compute='_compute_last_cip_info', store=True)
    last_cip_id = fields.Many2one('fleet.vehicle.cip', 'Last CIP', compute='_compute_last_cip_info', store=True)
    time_since_last_cip = fields.Float('Hours Since Last CIP', compute='_compute_time_since_last_cip')
    cip_status = fields.Selection([
        ('clean', 'Clean'),
        ('requires_sterilization', 'Requires Sterilization'),
        ('requires_full_cip', 'Requires Full CIP'),
        ('unknown', 'Unknown')
    ], string='CIP Status', default='unknown', compute='_compute_cip_status', store=True)
    cip_ids = fields.One2many('fleet.vehicle.cip', 'trip_id', 'CIP Records')

    @api.depends('cip_ids')
    def _compute_cip_count(self):
        for trip in self:
            trip.cip_count = len(trip.cip_ids)

    @api.depends('cip_ids')
    def _compute_last_cip_info(self):
        for trip in self:
            last_cip = self.env['fleet.vehicle.cip'].search([
                ('trip_id', '=', trip.id)
            ], order='create_date desc', limit=1)
            trip.last_cip_id = last_cip.id if last_cip else False
            trip.last_cip_time = last_cip.create_date if last_cip else False

    @api.depends('last_cip_time')
    def _compute_time_since_last_cip(self):
        for trip in self:
            if trip.last_cip_time:
                delta = fields.Datetime.now() - fields.Datetime.from_string(trip.last_cip_time)
                trip.time_since_last_cip = delta.total_seconds() / 3600  # Convert to hours
            else:
                trip.time_since_last_cip = 0.0

    @api.depends('time_since_last_cip')
    def _compute_cip_status(self):
        for trip in self:
            if trip.vehicle_id.fleet_body_type != 'tanker':
                trip.cip_status = 'unknown'
                continue

            if not trip.time_since_last_cip:
                # trip.cip_status = 'requires_full_cip'
                trip.cip_status = 'unknown'
            elif trip.time_since_last_cip < 24:
                trip.cip_status = 'clean'
            elif trip.time_since_last_cip > 24 and trip.time_since_last_cip < 48:
                trip.cip_status = 'requires_sterilization'
            else:
                trip.cip_status = 'requires_full_cip'

    def action_view_cip_records(self):
        self.ensure_one()
        return {
            'name': 'CIP Records',
            'type': 'ir.actions.act_window',
            'res_model': 'fleet.vehicle.cip',
            'view_mode': 'tree,form',
            'domain': [('trip_id', '=', self.id)],
            'context': {
                'default_trip_id': self.id,
                'default_vehicle_id': self.vehicle_id.id,
            }
        }

    def action_create_cip(self):
        self.ensure_one()
        return {
            'name': 'Create CIP',
            'type': 'ir.actions.act_window',
            # 'res_model': 'fleet.vehicle.cip',
            'res_model': 'fleet.cip',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_vehicle_id': self.vehicle_id.id,
                # 'default_trip_id': self.id,
                'default_fleet_trip_id': self.id,
            }
        }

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

    # Computed fields
    trip_count = fields.Integer(compute='_compute_trip_count', string='Trip Count')
    trip_ids = fields.One2many('fleet.trip', 'vehicle_id', string='Trips', compute='_compute_trip_ids')
    last_trip_time = fields.Datetime(string='Last Trip Time', compute='_compute_last_trip_info', store=True)
    last_trip_id = fields.Many2one('fleet.trip', string='Last Trip', compute='_compute_last_trip_info', store=True)
    time_since_last_trip = fields.Float(string='Time Since Last Trip', compute='_compute_last_trip_info', store=True)
    trip_status = fields.Selection([
        ('scheduled', 'Scheduled'),
        ('active', 'Active'),
        ('delayed', 'Delayed'),
        ('overdue', 'Overdue'),
        ('completed', 'Completed')
    ], string='Trip Status', compute='_compute_trip_status', store=True)
    name = fields.Char(string='Trip ID', readonly=True, default='New', copy=False)

    # Improvised state machine to match the process description

    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    # --- Core Trip Information ---
    trip_date = fields.Date('Trip Date', default=fields.Date.context_today, tracking=True,
                            help="Date when the trip is scheduled or started")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('at_factory', 'At Factory'),
        ('in_progress', 'In Trip'),
        ('awaiting_gate_in', 'Awaiting for Gate In'),
        ('awaiting_gate_out', 'Awaiting for Gate Out'),
        ('awaiting_gross_weight', 'Awaiting for Gross Weight'),
        ('awaiting_qc', 'Awaiting for QC'),
        ('awaiting_unloading', 'Awaiting for Unloading'),
        ('awaiting_tare_weight', 'Awaiting for Tare Weight'),
        ('awaiting_cip', 'Awaiting for CIP'),
        ('finished', 'Finished'),
        ('milk_receipted', 'Milk Receipted'),
        ('cancelled', 'Cancelled'),
        ('aborted', 'Aborted'),
    ], string='Status', default='draft', readonly=True, tracking=True)

    fleet_status = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('awaiting_gate_out', 'Awaiting for Gate Out'),
        ('in_progress', 'In Trip'),
        ('finished', 'Finished Trip'),
        ('cancelled', 'Cancelled'),
        ('aborted', 'Aborted'),
    ], string='Fleet Status', default='draft',compute='_compute_fleet_status' ,readonly=True, tracking=True)

    @api.depends('state')
    def _compute_fleet_status(self):
        for trip in self:
            if trip.state == 'draft':
                trip.fleet_status = 'draft'
            elif trip.state == 'confirmed':
                trip.fleet_status = 'confirmed'
            elif trip.state == 'at_factory':
                trip.fleet_status = 'in_progress'
            elif trip.state == 'in_progress':
                trip.fleet_status = 'in_progress'
            elif trip.state == 'awaiting_gate_in':
                trip.fleet_status = 'in_progress'
            elif trip.state == 'awaiting_gate_out':
                trip.fleet_status = 'awaiting_gate_out'
            elif trip.state == 'finished':
                trip.fleet_status = 'finished'
            elif trip.state == 'cancelled':
                trip.fleet_status = 'cancelled'
            elif trip.state == 'aborted':
                trip.fleet_status = 'aborted'
            else:
                trip.fleet_status = 'finished'

    # trip_requisition_ids = fields.One2many('trip.requisition.line', 'trip_id', string='Trip Requisition(s)')
    #
    # requisition_ids = fields.One2many('milk.tanker.requisition', 'trip_id', string='Requisition(s)')
    # chilling_center_ids = fields.One2many('res.company', 'trip_id', string='Chilling Center(s)',
    #                                       compute='_compute_chilling_center_ids')
    # trip_stops = fields.One2many('fleet.trip.stop', 'trip_id', string='Trip Stops')
    trip_requisition_ids = fields.One2many('trip.requisition.line', 'trip_id', string='Trip Requisitions')

    # This field is now a computed, read-only view of the requisitions
    requisition_ids = fields.Many2many(
        'milk.tanker.requisition',
        string='Requisitions',
        compute='_compute_requisition_ids',
        help="Technical field to view all requisitions linked through the trip lines."
    )

    related_requisition_ids = fields.Many2many(
        'milk.tanker.requisition', 'related_requisition_id_rels',
        string='Related Requisitions',
        help="Technical field to view all requisitions linked through the trip lines."
    )

    allowed_area_ids = fields.Many2many(
        'area.area',
        string='Allowed Area(s)')
    route_ids = fields.Many2many(
        'fleet.route',
        string='Route(s)',
        compute='_compute_trip_locations',
        store=True
    )
    subroute_id = fields.Many2one(
        'fleet.route',
        string='Subroute',
    )

    trip_stops = fields.One2many('fleet.trip.stop', 'trip_id', string='Trip Stops')

    @api.onchange('trip_requisition_ids', 'trip_requisition_ids.trip_sequence')
    def _onchange_trip_requisition_ids(self):
        for trip in self:
            if trip.trip_stops:
                trip.trip_stops = [(5, 0, 0)]
                trip._compute_trip_locations()

    @api.depends('trip_requisition_ids.requisition_id', 'trip_requisition_ids.trip_sequence')
    def _compute_requisition_ids(self):
        """Computes the related requisitions for easy access."""
        for trip in self:
            # trip.trip_requisition_ids = trip.trip_requisition_ids.sorted(key=lambda req: req.trip_sequence).mapped('requisition_id')
            trip.requisition_ids = trip.trip_requisition_ids.sorted(key=lambda req: req.trip_sequence).mapped(
                'requisition_id')

    @api.depends('trip_requisition_ids.trip_sequence', 'trip_requisition_ids.company_id',
                 'trip_requisition_ids.route_id')
    def _compute_trip_locations(self):
        """
        CORRECTED: This compute method now ONLY calculates and sets field values.
        It does NOT have side effects like creating records.
        """
        for trip in self:
            reqs = trip.trip_requisition_ids.sorted(key=lambda req: req.trip_sequence)
            centers = reqs.filtered(lambda req: req.company_id.is_chilling_center == True).mapped('company_id')
            # trip.chilling_center_ids = [(6, 0, centers.ids)]
            trip.route_ids = [(6, 0, centers.mapped('route_id').ids)]

    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle', tracking=True, )
    fleet_body_type = fields.Selection(
        related='vehicle_id.fleet_body_type',
        string='Vehicle Body Type',
        store=True,
        readonly=True,
        tracking=True,
        help="The body type of the vehicle"
    )

    @api.constrains('vehicle_id')
    def _check_vehicle(self):
        for trip in self:
            if trip.state in ['confirmed', 'awaiting_gate_out', 'awaiting_gate_in', 'in_progress']:
                other_trip_state = trip.vehicle_id.trip_ids.filtered(lambda x: x.state in trip.state)
                if other_trip_state:
                    raise UserError(f"Vehicle is already in {trip.state}.")

    def _get_default_driver(self):
        return self.vehicle_id.bdfp_driver_id

    def _get_default_helper(self):
        return self.vehicle_id.helper_id

    driver_id = fields.Many2one('hr.employee', string='Driver', tracking=True,
                                related='vehicle_id.bdfp_driver_id',
                                domain=[('is_driver_helper', '=', True), ('driver_designation', '=', 'driver'),
                                        ('driver_status', '=', 'available')], store=True)

    helper_id = fields.Many2one('hr.employee', string='Helper', related='vehicle_id.helper_id',
                                domain=[('is_driver_helper', '=', True), ('driver_designation', '=', 'helper'),
                                        ('driver_status', '=', 'available')], tracking=True,
                                store=True)
    start_location_id = fields.Many2one('res.company', string='Start Point', help="Starting point of the trip",
                                        default=lambda self: self.env.user.company_id)
    # route_ids = fields.Many2many('fleet.route', string='Route(s)')
    # starting_factory_id = fields.Many2one('res.company', string='Starting Factory', help="Starting factory of the trip")
    ending_location_id = fields.Many2one('res.company', string='Ending Point', help="Ending point of the trip",
                                         default=lambda self: self.env.user.company_id)
    current_position = fields.Many2one('res.company', string='Current Position',
                                       default=lambda self: self.start_location_id)
    next_position = fields.Many2one('res.company', string='Next Position')
    total_collected = fields.Float(string='Total Collected Milk')
    # --- Trip Classification (from requirements) ---
    trip_type = fields.Selection([
        ('milk_collection', 'Milk Collection'),
        ('product_delivery', 'Product Delivery'),
        ('staff_transport', 'Staff Transport'),
        ('maintenance', 'Maintenance'),
        ('other', 'Other'),
    ], string='Trip Type', default='milk_collection', required=True)
    movement_type = fields.Selection([
        ('inward', 'Inward'),
        ('outward', 'Outward'),
    ], string='Movement Type', default='inward', required=True)

    def _validate_vehicle_state(self):
        for trip in self:
            if trip.vehicle_id.state != 'available':
                raise UserError("Vehicle must be available to create a trip.")
            if trip.driver_id.driver_status != 'available':
                raise UserError("Driver must be available to create a trip.")
            if trip.helper_id.driver_status != 'available':
                raise UserError("Helper must be available to create a trip.")

    @api.constrains('vehicle_id', 'movement_type', 'trip_type')
    def _check_vehicle_movement(self):
        for trip in self:
            if trip.movement_type == 'inward' and trip.vehicle_id.fleet_body_type != 'Tanker' and trip.trip_type != 'milk_collection':
                raise UserError("Vehicle body type must be 'Tanker' for inward milk collection trips.")

    distance_type = fields.Selection([
        ('short_haul', 'Short Haul'),
        ('long_haul', 'Long Haul'),
    ], string='Distance Type', default='short_haul')

    financial_status = fields.Selection([
        ('paid', 'Paid'),
        ('unpaid', 'Unpaid'),
    ], string='Financial Status', default='unpaid')

    # --- Load Information (from requirements) ---
    item_type = fields.Selection([
        ('raw_milk', 'Raw Milk'),
        ('finished_goods', 'Finished Goods'),
        ('personnel', 'Personnel'),
        ('equipment', 'Equipment'),
        ('other', 'Other'),
    ], string='Item Type', default='raw_milk')

    @api.depends('requisition_ids')
    def _compute_item_type(self):
        for rec in self:
            rec.item_type = 'raw_milk'
            rec.trip_type = 'milk_collection'

    vehicle_capacity = fields.Float(string='Vehicle Capacity', related='vehicle_id.capacity')
    item_quantity = fields.Float(string='Quantity', compute='_compute_item_quantity')
    item_value = fields.Float(string='Value', help="Monetary value of the items being transported.")

    @api.constrains('item_type')
    def _check_item_type(self):
        for trip in self:
            if trip.trip_type == 'milk_collection' and trip.item_type != 'raw_milk':
                raise UserError("Item type must be 'Raw Milk' for milk collection trips.")
            if trip.trip_type == 'product_delivery' and trip.item_type != 'finished_goods':
                raise UserError("Item type must be 'Finished Goods' for product delivery trips.")
            if trip.trip_type == 'staff_transport' and trip.item_type != 'personnel':
                raise UserError("Item type must be 'Personnel' for staff transport trips.")
            # if trip.trip_type == 'maintenance' and trip.item_type != 'equipment':
            #     raise UserError("Item type must be 'Equipment' for maintenance trips.")

    @api.depends('requisition_ids', 'vehicle_id', 'item_type')
    def _compute_item_quantity(self):
        for trip in self:
            if trip:
                item_quantity = sum(req.quantity for req in trip.requisition_ids)
                # self._validate_capacity()
                trip.item_quantity = item_quantity

    def _validate_capacity(self):
        for trip in self:
            item_quantity = sum(req.quantity for req in trip.requisition_ids)
            if trip.vehicle_id and item_quantity > trip.vehicle_capacity and trip.item_type == 'raw_milk':
                raise UserError("Item quantity exceeds vehicle capacity.")

    # @api.depends('requisition_ids')
    # def _compute_item_value(self):
    #     for trip in self:
    #         trip.item_value = sum(req.value for req in trip.requisition_ids)

    # --- Timestamps & Odometer Readings ---
    starting_date = fields.Datetime(string='Planned Start Time')
    ending_date = fields.Datetime(string='Planned End Time')
    trip_start_time = fields.Datetime(string='Actual Trip Start Time', readonly=True)
    factory_gate_out_time = fields.Datetime(string='Factory Gate Out Time', readonly=True)
    trip_end_time = fields.Datetime(string='Actual Trip End Time', readonly=True)
    trip_duration = fields.Float(string='Trip Duration', compute='_compute_trip_duration', readonly=True)
    trip_duration_time = fields.Char(string='Trip Duration Time', compute='_compute_trip_duration', readonly=True)

    @api.depends('trip_start_time', 'trip_end_time')
    def _compute_trip_duration(self):
        for trip in self:
            if trip.trip_start_time and trip.trip_end_time:
                total_secs = (trip.trip_end_time - trip.trip_start_time).total_seconds()
                trip.trip_duration = total_secs / 3600
                trip.trip_duration_time = f"{total_secs // 3600} Hr {total_secs % 3600 // 60} Min {total_secs % 60} Sec"
            else:
                trip.trip_duration = 0
                trip.trip_duration_time = '0 Hr 0 Min 0 Sec'

    milk_receipt_end_time = fields.Datetime(string='Milk Receipt End Time', readonly=True)
    starting_odometer = fields.Float(string='Starting Odometer', help="Odometer reading at the start of the trip.")
    ending_odometer = fields.Float(string='Ending Odometer', help="Odometer reading at the end of the trip.")

    # --- Logs and Extensions ---
    trip_log_ids = fields.One2many('fleet.vehicle.log', 'trip_id', string='Trip Logs')

    # delivery_ids = fields.One2many('fleet.trip.deliveries', 'trip_id', string='Milk Deliveries')
    # incident_ids = fields.One2many('fleet.trip.incident', 'trip_id', string='Incidents')

    distance_covered_from_odometer = fields.Float(string='Distance Covered (Odometer)',
                                                  help="Distance covered during the trip.",
                                                  compute='_compute_distance_covered_from_odometer')

    @api.depends('starting_odometer', 'ending_odometer')
    def _compute_distance_covered_from_odometer(self):
        for trip in self:
            if trip.starting_odometer and trip.ending_odometer:
                trip.distance_covered_from_odometer = trip.ending_odometer - trip.starting_odometer
            else:
                trip.distance_covered_from_odometer = 0

    distance_km = fields.Float('Distance (km)', tracking=True, digits=(12, 2),
                               help="Total distance of the trip in kilometers")
    distance_covered = fields.Float(string='Distance Covered', help="Distance covered during the trip.", tracking=True,
                                    default=lambda self: self.distance_covered_from_odometer)
    duration = fields.Float('Duration (hours)', digits=(12, 2),
                            help="Total duration of the trip in hours")
    last_trip_time = fields.Datetime('Last Trip Time', readonly=True)
    last_trip_id = fields.Many2one('fleet.trip', 'Last Trip', readonly=True)
    time_since_last_trip = fields.Float('Time Since Last Trip (hours)', readonly=True)
    trip_status = fields.Selection([
        ('scheduled', 'Scheduled'),
        ('active', 'Active'),
        ('delayed', 'Delayed'),
        ('overdue', 'Overdue'),
        ('completed', 'Completed')
    ], string='Trip Status', default='scheduled', tracking=True)
    trip_count = fields.Integer('Trip Count', compute='_compute_trip_count')
    trip_ids = fields.One2many('fleet.trip', 'last_trip_id', 'Trip History')
    fuel_consumption_ids = fields.One2many('fuel.consumption', 'trip_id', string='Fuel Consumption')
    fuel_consumption_count = fields.Integer(
        compute='_compute_fuel_consumption_count',
        string='Fuel Records'
    )
    allowance_id = fields.Many2one('trip.allowance', string='Allowance',
                                   default=lambda self: self.env['trip.allowance'].search([('is_default', '=', True)]))
    driver_allowance = fields.Float(string='Driver Allowance (Tk)', compute="_compute_allowance", tracking=True,
                                    store=True)
    helper_allowance = fields.Float(string='Helper Allowance (Tk)', compute="_compute_allowance", tracking=True,
                                    store=True)

    @api.depends()
    def _compute_trip_count(self):
        for trip in self:
            trip.trip_count = self.search_count([('last_trip_id', '=', trip.id)])

    @api.depends('allowance_id', 'distance_covered', 'state')
    def _compute_allowance(self):
        for trip in self:
            trip.helper_allowance = 0
            trip.driver_allowance = 0
            if trip.state in ('finished', 'aborted', 'cancelled', 'awaiting_gross_weight'):
                if not trip.allowance_id:
                    raise UserError("Allowance For this Trip not found")
                if not trip.distance_covered:
                    trip.helper_allowance = 0
                    trip.driver_allowance = 0
                allowance_lines = trip.allowance_id.line_ids
                if not allowance_lines:
                    raise UserError("Allowance lines not found")
                this_line = allowance_lines.filtered(
                    lambda x: x.distance_from <= trip.distance_covered <= x.distance_to)
                if not this_line:
                    raise UserError("Allowance line for this distance found")
                trip.helper_allowance = this_line.helper_allowance_per_km * trip.distance_covered
                trip.driver_allowance = this_line.driver_allowance_per_km * trip.distance_covered

    def action_add_requisitions_to_trip(self, milk_transfers):
        """
        Public method to add one or more new requisitions to a trip
        and automatically rebuild the trip stops.

        This assumes your 'write' method override is in place.

        :param new_requisitions: A recordset of 'milk.tanker.requisition'
        """
        self.ensure_one()
        new_requisitions = milk_transfers.tanker_requisition_id
        # --- 1. Validation ---
        if self.state in ('finished', 'cancelled', 'aborted'):
            raise UserError(_("You cannot add new stops to a trip that is finished or cancelled."))

        if not milk_transfers:
            return True

        if not new_requisitions:
            return True  # Nothing to add

        # Check requisition states
        if any(new_requisitions.filtered(lambda x: x.state not in ('approved', 'confirmed')).mapped('state')):
            raise UserError(_("All new requisitions must be in an 'Approved' or 'Confirmed' state."))

        # Filter out requisitions already on the trip
        existing_req_ids = self.trip_requisition_ids.mapped('requisition_id').ids
        reqs_to_add = new_requisitions.filtered(lambda r: r.id not in existing_req_ids)

        if not reqs_to_add:
            # You can raise an error or just return silently
            # raise UserError(_("The selected requisitions are already on this trip."))
            return True  # All requisitions were already present

        # --- 2. Create new Trip Requisition Lines ---
        vals_list = []
        # Find the highest existing sequence to append the new ones
        current_sequences = self.trip_requisition_ids.mapped(
            lambda l: int(l.trip_sequence) if l.trip_sequence and l.trip_sequence.isdigit() else 0
        )
        new_seq = max(current_sequences or [0])

        for req in reqs_to_add:
            new_seq += 1
            vals_list.append((0, 0, {
                'requisition_id': req.id,
                'trip_sequence': str(new_seq),  # Your field is Char
            }))

        # --- 3. Trigger the update ---
        if vals_list:
            # This write() call will trigger your 'write' override
            # which in turn calls _rebuild_trip_stops().
            self.write({'trip_requisition_ids': vals_list})

            # Also update the requisitions' states
            reqs_to_add.write({'state': 'trip_confirmed'})

        return True

    @api.depends('fuel_consumption_ids')
    def _compute_fuel_consumption_count(self):
        for trip in self:
            trip.fuel_consumption_count = len(trip.fuel_consumption_ids)

    def action_view_fuel_consumption(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Fuel Consumption',
            'res_model': 'fuel.consumption',
            'view_mode': 'list,form',
            'domain': [('trip_id', '=', self.id)],
            'context': {'create': False, 'delete': False}
        }

    def action_create_fuel_consumption(self):
        """
        This action is triggered by the 'Fuel' smart button.
        It opens the list of fuel consumption records for the current trip.
        The context pre-fills the form with trip data when creating a new record.
        """
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Fuel Consumption',
            'res_model': 'fuel.consumption',
            'view_mode': 'list,form',
            'domain': [('trip_id', '=', self.id)],
            'context': {
                'default_trip_id': self.id,
                'default_vehicle_id': self.vehicle_id.id,
                'default_driver_id': self.driver_id.id,
            }
        }

    def _create_trip_log(self, event_type, odometer=False):
        """Helper method to create a trip log entry."""
        self.ensure_one()
        # odometer_reading = odometer or (
        #     self.starting_odometer if event_type == 'factory_out' else self.ending_odometer if event_type == 'factory_in' else 0)
        company_id = self.env.company.id
        self.env['fleet.vehicle.log'].create({
            'trip_id': self.id,
            'event_type': event_type,
            'timestamp': fields.Datetime.now(),
            'location_id': company_id
        })

    # --- Action Buttons ---

    def action_confirm(self, from_extend=False):
        """
        Confirms the trip, validates it, assigns a route,
        generates stops, and updates related requisitions.

        This method is now a coordinator, calling atomic helper methods.
        """
        for trip in self:
            # Operation 1: Validate the trip
            can_process_stops = trip._validate_trip_for_confirmation(from_extend)

            # if can_process_stops:
            # Operation 2: Find or create a route and assign it
            # trip._assign_subroute_from_stops()

            # Operation 3: Generate the trip_stops for this specific trip
            # trip._generate_trip_stops_from_ccs()

            # Operation 4: Update related requisitions
            trip._update_related_requisitions()

            # Operation 5: Set the final state
            trip.write({'state': 'awaiting_gate_out'})

    # -------------------------------------------------------------------------
    # HELPER METHODS (Atomic Operations)
    # -------------------------------------------------------------------------

    def _validate_trip_for_confirmation(self, from_extend=False):
        """
        Runs all pre-confirmation validation checks.
        Returns True if stop/route processing can continue.
        """
        self.ensure_one()
        self._validate_capacity()
        if not from_extend:
            self._validate_vehicle_state()
        if self.driver_id.driver_status != 'available':
            raise UserError("Driver must be available to create a trip.")
        if self.helper_id.driver_status != 'available':
            raise UserError("Helper must be available to create a trip.")
        if self.vehicle_id.state != 'available':
            raise UserError("Vehicle must be available to create a trip.")
        # This check protects both route logic and stop generation logic
        if not self.chilling_center_ids or not self.start_location_id or not self.ending_location_id:
            return False

        return True

    def _assign_subroute_from_stops(self):
        """
        Finds an existing route that matches the trip's stops.
        If no route is found, it creates a new (inactive) subroute.
        Assigns the result to the trip's 'subroute_id'.
        """
        self.ensure_one()
        route_sudo = self.env['fleet.route'].sudo()
        chilling_center_ids = set(self.trip_requisition_ids.mapped('company_id').ids)

        existing_route = self._find_existing_route(chilling_center_ids, route_sudo)

        subroute_to_assign_id = False
        if not existing_route and len(self.route_ids) > 1:
            # Create a new inactive route
            new_subroute = self._create_new_subroute_from_trip()
            if new_subroute:
                subroute_to_assign_id = new_subroute.id
        else:
            # Use an existing route
            if len(self.route_ids) == 1:
                subroute_to_assign_id = self.route_ids[0].id
            elif existing_route:
                subroute_to_assign_id = existing_route.id

        if subroute_to_assign_id:
            self.write({'subroute_id': subroute_to_assign_id})

    def _find_existing_route(self, chilling_center_ids, route_sudo):
        """
        Searches all routes (active and inactive) to find one that
        contains all the required chilling centers.

        :param chilling_center_ids: set() of company IDs
        :param route_sudo: sudo'd 'fleet.route' browse record
        :return: 'fleet.route' record or None
        """
        if not chilling_center_ids:
            return None

        # Search active and inactive routes
        all_routes = route_sudo.search([('active', 'in', [True, False])])

        for route in all_routes:
            route_chilling_center_ids = set(route.chilling_center_ids.mapped('id'))
            if chilling_center_ids.issubset(route_chilling_center_ids):
                return route
        return None

    def _create_new_subroute_from_trip(self):
        """
        Creates a new, inactive 'fleet.route' based on the trip's stops.
        This also clears the trip's existing 'trip_stops'.

        :return: 'fleet.route' record or None
        """
        self.ensure_one()
        all_ccs = [self.start_location_id] + list(self.chilling_center_ids) + [self.ending_location_id]

        route_stops_vals = []
        for i in range(len(all_ccs) - 1):
            route_stops_vals.append((0, 0, {
                'sequence': i + 1,
                'from_company_id': all_ccs[i].id,
                'to_company_id': all_ccs[i + 1].id,
            }))

        if route_stops_vals:
            # Clear existing trip stops before creating the route
            self.write({'trip_stops': [(5, 0, 0)]})

            return self.env['fleet.route'].create({
                'route_name': f"Route from {self.name}",
                'active': False,  # Created as inactive for review
                'start_location_id': self.start_location_id.id,
                'end_location_id': self.ending_location_id.id,
                'stop_ids': route_stops_vals,
                'company_id': self.driver_id.company_id.id if self.driver_id else self.env.company.id,
            })
        return None

    def _generate_trip_stops_from_ccs(self):
        """
        Generates the 'trip_stops' (O2M) for the trip itself,
        based on the start, chilling centers, and end locations.
        """
        self.ensure_one()
        stops_in_order = self.chilling_center_ids
        all_locations = [self.start_location_id] + list(stops_in_order) + [self.ending_location_id]

        stops_vals = []
        for i in range(len(all_locations) - 1):
            stops_vals.append((0, 0, {
                'from_company_id': all_locations[i].id,
                'to_company_id': all_locations[i + 1].id,
            }))

        if stops_vals:
            # This write *replaces* any stops cleared by _create_new_subroute_from_trip
            self.write({'trip_stops': stops_vals})

    def _update_related_requisitions(self):
        """
        Updates all related requisitions ('requisition_ids' and
        'trip_requisition_ids') to link them to this trip and set
        their state to 'trip_confirmed'.

        This method is optimized to reduce database writes.
        """
        self.ensure_one()

        # Update 'requisition_ids'
        if self.requisition_ids:
            self.requisition_ids.write({
                'state': 'trip_confirmed',
                'trip_id': self.id
            })

        # Update 'trip_requisition_ids'
        if self.trip_requisition_ids:
            # Avoid writing 'state' if it's not on this model
            self.trip_requisition_ids.write({'trip_id': self.id})

    # def action_confirm(self, from_extend=False):
    #     route_sudo = self.env['fleet.route'].sudo()
    #     for trip in self:
    #         self._validate_capacity()
    #         if not from_extend:
    #             self._validate_vehicle_state()
    #         if trip.chilling_center_ids and trip.start_location_id and trip.ending_location_id:
    #             chilling_center_ids = set(trip.trip_requisition_ids.mapped('company_id').ids)
    #             for req in trip.requisition_ids:
    #                 req.state = 'trip_confirmed'
    #             # Find if an existing route already covers all these chilling centers
    #             existing_route_found = None
    #             if chilling_center_ids:
    #                 active_routes = route_sudo.search([])
    #                 inactive_routes = route_sudo.search([('active', '=', False)])
    #                 all_routes = active_routes | inactive_routes
    #                 for route in all_routes:
    #                     route_chilling_center_ids = set(route.chilling_center_ids.mapped('id'))
    #
    #                     if chilling_center_ids.issubset(route_chilling_center_ids):
    #                         existing_route_found = route
    #                         break
    #             if not existing_route_found and len(trip.route_ids) > 1:
    #                 # stops_in_order_for_route = trip.trip_requisition_ids.mapped('company_id')
    #                 # all_locations_for_route = [trip.start_location_id] + list(stops_in_order_for_route) + [
    #                 #     trip.ending_location_id]
    #                 all_ccs = list(trip.chilling_center_ids)
    #                 all_ccs.insert(0, trip.start_location_id)
    #                 all_ccs.append(trip.ending_location_id)
    #                 route_stops_vals = []
    #                 for i in range(len(all_ccs) - 1):
    #                     route_stops_vals.append((0, 0, {
    #                         'sequence': i + 1,
    #                         'from_company_id': all_ccs[i].id,
    #                         'to_company_id': all_ccs[i + 1].id,
    #                     }))
    #
    #                 if route_stops_vals:
    #                     self.trip_stops = [(5, 0, 0)]
    #                     new_subroute = self.env['fleet.route'].create({
    #                         'route_name': f"Route from {trip.name}",
    #                         'active': False,  # Created as inactive for review
    #                         'start_location_id': trip.start_location_id.id,
    #                         'end_location_id': trip.ending_location_id.id,
    #                         'stop_ids': route_stops_vals,
    #                         'company_id': trip.driver_id.company_id.id if trip.driver_id else self.env.company.id,
    #                     })
    #                     trip.write({'subroute_id': new_subroute.id})
    #
    #             else:
    #                 if len(trip.route_ids) == 1:
    #                     trip.write({'subroute_id': trip.route_ids[0].id})
    #                 else:
    #                     trip.write({'subroute_id': existing_route_found.id})
    #
    #             # Assuming chilling centers are intermediate stops.
    #             # You may need to add sorting logic here based on the route sequence.
    #
    #         stops_in_order = trip.chilling_center_ids
    #
    #         all_locations = [trip.start_location_id] + list(stops_in_order) + [trip.ending_location_id]
    #
    #         stops_vals = []
    #         for i in range(len(all_locations) - 1):
    #             stops_vals.append((0, 0, {
    #                 'from_company_id': all_locations[i].id,
    #                 'to_company_id': all_locations[i + 1].id,
    #             }))
    #
    #         if stops_vals:
    #             # Use write to add the stops to the newly created trip
    #             trip.write({'trip_stops': stops_vals})
    #         for reqs in trip.trip_requisition_ids:
    #             reqs.write({'trip_id': trip.id})
    #         for treq in trip.requisition_ids:
    #             treq.write({'trip_id': trip.id})
    #         trip.write({'state': 'awaiting_gate_out'})

    def action_move_to_factory(self):
        """Action for when the vehicle is ready at the factory gate."""
        self.write({'state': 'at_factory'})
        if self.vehicle_id:
            self.vehicle_id.write({'state': 'in_trip'})
        if self.driver_id:
            self.driver_id.write({'driver_status': 'in_trip'})
        if self.helper_id:
            self.helper_id.write({'driver_status': 'in_trip'})

    def action_gate_out(self):
        """Triggered by Security Officer. Starts the trip."""
        if not self.starting_odometer:
            raise UserError("Please enter the Starting Odometer reading before Gate Out.")
        now = fields.Datetime.now()
        self.write({
            'state': 'in_progress',
            'trip_start_time': now,
            'factory_gate_out_time': now
        })
        # self._create_trip_log(company_id=self.start_location_id, event_type='factory_out')
        self._create_trip_log(event_type='factory_out')

    def action_gate_in(self):
        """Triggered upon return to the factory."""
        if not self.ending_odometer:
            raise UserError("Please enter the Ending Odometer reading before Gate In.")
        self.write({'state': 'finished', 'trip_end_time': fields.Datetime.now()})
        self._create_trip_log('factory_in')
        # Release resources
        if self.vehicle_id:
            self.vehicle_id.write({'state': 'available'})
        if self.driver_id:
            self.driver_id.write({'driver_status': 'available'})
        if self.helper_id:
            self.helper_id.write({'driver_status': 'available'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})
        # Release resources if they were allocated
        if self.vehicle_id.state == 'in_trip':
            self.vehicle_id.write({'state': 'available'})
        if self.driver_id.driver_status == 'in_trip':
            self.driver_id.write({'driver_status': 'available'})
        if self.helper_id.driver_status == 'in_trip':
            self.helper_id.write({'driver_status': 'available'})

    # --- Checkpoint Actions ---
    def action_fuel_pump_in(self):
        self._create_trip_log('fuel_in')

    def action_fuel_pump_out(self):
        self._create_trip_log('fuel_out')

    def action_workshop_in(self):
        self._create_trip_log('workshop_in')

    def action_workshop_out(self):
        self._create_trip_log('workshop_out')

    def action_trip_stop(self):
        self._create_trip_log('trip_stop')
        self.write({'state': 'finished'})

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('fleet.trip') or 'New'

        return super(FleetTrip, self).create(vals_list)

    @api.depends('name', 'vehicle_id.name', 'vehicle_id.vehicle_code')
    def _compute_display_name(self):
        for record in self:
            name_parts = [record.name or 'New Trip']
            if record.vehicle_id:
                name_parts.append(f"({record.vehicle_id.name})")
            if record.vehicle_id.vehicle_code:
                name_parts.append(f"({record.vehicle_id.vehicle_code})")
            record.display_name = ' - '.join(name_parts)

    @api.depends('vehicle_id')
    def _compute_trip_count(self):
        """Compute the number of trips for each vehicle."""
        for trip in self:
            if trip.vehicle_id:
                trip.trip_count = self.search_count([('vehicle_id', '=', trip.vehicle_id.id)])
            else:
                trip.trip_count = 0

    @api.depends('vehicle_id')
    def _compute_trip_ids(self):
        """Compute the list of trips for the current vehicle."""
        for trip in self:
            if trip.vehicle_id:
                trip.trip_ids = self.search([('vehicle_id', '=', trip.vehicle_id.id)])
            else:
                trip.trip_ids = self.env['fleet.trip']  # Empty recordset

    @api.depends('vehicle_id', 'starting_date', 'ending_date')
    def _compute_last_trip_info(self):
        """Compute last trip information for the vehicle."""
        for trip in self:
            if not trip.vehicle_id:
                trip.last_trip_time = False
                trip.last_trip_id = False
                trip.time_since_last_trip = 0.0
                continue

            # Get the most recent completed trip for this vehicle
            last_trip = self.search([
                ('vehicle_id', '=', trip.vehicle_id.id),
                ('state', '=', 'completed'),
                ('id', '!=', trip.id or 0)  # Exclude current trip if it exists
            ], order='ending_date desc', limit=1)

            if last_trip:
                trip.last_trip_id = last_trip.id
                trip.last_trip_time = last_trip.ending_date
                if last_trip.ending_date:
                    time_diff = fields.Datetime.now() - last_trip.ending_date
                    trip.time_since_last_trip = time_diff.total_seconds() / 3600  # Convert to hours
                else:
                    trip.time_since_last_trip = 0.0
            else:
                trip.last_trip_time = False
                trip.last_trip_id = False
                trip.time_since_last_trip = 0.0

    @api.depends('starting_date', 'ending_date', 'state')
    def _compute_trip_status(self):
        """Compute the current status of the trip."""
        now = fields.Datetime.now()
        for trip in self:
            if trip.state == 'completed':
                trip.trip_status = 'completed'
            elif trip.state == 'draft':
                trip.trip_status = 'scheduled'
            elif trip.starting_date and trip.ending_date:
                if now < trip.starting_date:
                    trip.trip_status = 'scheduled'
                elif now > trip.ending_date:
                    # If more than 2 hours overdue
                    overdue_hours = (now - trip.ending_date).total_seconds() / 3600
                    if overdue_hours > 2:
                        trip.trip_status = 'overdue'
                    else:
                        trip.trip_status = 'delayed'
                else:
                    trip.trip_status = 'active'
            else:
                trip.trip_status = 'scheduled'  # Default status

    def action_open_extend_wizard(self):
        """
        Opens the wizard to add new requisitions to the current trip.
        """
        self.ensure_one()
        self._validate_capacity()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Extend Trip'),
            'res_model': 'fleet.trip.extend.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_trip_id': self.id,
            }
        }

    def action_view_trip_records(self):
        """
        Action to view all trip records for the current vehicle.
        """
        self.ensure_one()
        return {
            'name': _('Trip Records'),
            'type': 'ir.actions.act_window',
            'res_model': 'fleet.trip',
            'view_mode': 'tree,form',
            'domain': [('vehicle_id', '=', self.vehicle_id.id)],
            'context': {
                'default_vehicle_id': self.vehicle_id.id,
                'search_default_group_by_vehicle': False,
            },
        }

    def action_create_trip(self):
        """
        Action to create a new trip for the current vehicle.
        """
        self.ensure_one()
        return {
            'name': _('Create Trip'),
            'type': 'ir.actions.act_window',
            'res_model': 'fleet.trip',
            'view_mode': 'form',
            'context': {
                'default_vehicle_id': self.vehicle_id.id,
                'default_driver_id': self.driver_id.id,
                'default_helper_id': self.helper_id.id,
                'default_start_location_id': self.ending_location_id.id or self.env.user.company_id.id,
            },
            'target': 'current',
        }

    def action_check_trip_status(self):
        """
        Action to check and update the trip status.
        """
        self.ensure_one()
        now = fields.Datetime.now()
        if self.ending_date and self.ending_date < now:
            self.write({'trip_status': 'overdue'})
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Trip Status'),
                    'message': _('Trip is overdue!'),
                    'type': 'warning',
                    'sticky': False,
                }
            }
        elif self.starting_date and self.starting_date > now:
            self.write({'trip_status': 'scheduled'})
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Trip Status'),
                    'message': _('Trip is scheduled.'),
                    'type': 'info',
                    'sticky': False,
                }
            }
        else:
            self.write({'trip_status': 'active'})
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Trip Status'),
                    'message': _('Trip is active.'),
                    'type': 'success',
                    'sticky': False,
                }
            }


class HrEmployee(models.Model):
    """
    Inherit HrEmployee to add trip tracking and compensation calculation.
    """
    _inherit = 'hr.employee'

    driver_trip_ids = fields.One2many('fleet.trip', 'driver_id', string='Trips as Driver')
    helper_trip_ids = fields.One2many('fleet.trip', 'helper_id', string='Trips as Helper')

    total_trip_count = fields.Integer(
        compute='_compute_trip_details',
        string='Total Trips'
    )
    total_paid_allowance_earned = fields.Float(
        compute='_compute_trip_details',
        string='Total Paid Allowance Earned',
        help="Total Allowance Earned from completed trips that have been marked as paid."
    )
    # total_unpaid_distance_completed = fields.Float(
    #     compute='_compute_trip_details',
    #     string='Total Unpaid Distance (KM)',
    #     help="Total distance from completed trips that have not yet been marked as paid."
    # )
    total_compensation_earned = fields.Float(
        compute='_compute_trip_details',
        string='Total Allowance Earned (from Unpaid Trips)'
    )

    fuel_consumption_ids = fields.One2many('fuel.consumption', 'driver_id', string='Fuel Consumption')
    consumption_count = fields.Integer(
        compute='_compute_fuel_consumption',
        string='Total Fuel Consumption'
    )

    def _compute_fuel_consumption(self):
        for record in self:
            record.consumption_count = len(record.fuel_consumption_ids)

    def action_view_fuel_consumption(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'fuel.consumption',
            'name': 'Fuel Consumption',
            'domain': [('driver_id', '=', self.id)],
            'view_mode': 'list,form',
            'target': 'current',
        }

    def _get_all_trips(self):
        """Helper method to get all trips for an employee, both as driver and helper."""
        self.ensure_one()
        return self.driver_trip_ids | self.helper_trip_ids

    @api.depends('driver_trip_ids.state', 'helper_trip_ids.state',
                 'driver_trip_ids.trip_stops.distance_covered', 'helper_trip_ids.trip_stops.distance_covered',
                 'driver_trip_ids.financial_status', 'helper_trip_ids.financial_status')
    def _compute_trip_details(self):
        for employee in self:
            all_trips = employee._get_all_trips()
            completed_trips = all_trips.filtered(lambda t: t.state in ('finished', 'aborted', 'awaiting_gross_weight'))

            # Separate completed trips into paid and unpaid categories
            paid_trips = completed_trips.filtered(lambda t: t.financial_status == 'paid')
            unpaid_trips = completed_trips.filtered(lambda t: t.financial_status != 'paid')

            # Calculate the total distance for each category
            paid_driver_allowance = sum(sum(t.mapped('driver_allowance')) for t in paid_trips)
            paid_helper_allowance = sum(sum(t.mapped('helper_allowance')) for t in paid_trips)
            unpaid_driver_allowance = sum(sum(t.mapped('driver_allowance')) for t in unpaid_trips)
            unpaid_helper_allowance = sum(sum(t.mapped('helper_allowance')) for t in unpaid_trips)
            driver_unpaid_distance = 0
            helper_unpaid_distance = 0
            driver_paid_distance = 0
            helper_paid_distance = 0
            for trip in completed_trips:
                trip._compute_allowance()
                if trip.financial_status == 'paid':
                    if trip.driver_id.id == employee.id:
                        driver_paid_distance += trip.driver_allowance
                    if trip.helper_id.id == employee.id:
                        helper_paid_distance += trip.helper_allowance
                else:
                    if trip.driver_id.id == employee.id:
                        driver_unpaid_distance += trip.driver_allowance
                    if trip.helper_id.id == employee.id:
                        helper_unpaid_distance += trip.helper_allowance

                # driver_unpaid_distance = sum(
                #     sum(t.mapped('driver_allowance')) for t in employee.driver_trip_ids if t in unpaid_driver_allowance)
                # helper_unpaid_distance = sum(
                #     sum(t.mapped('helper_allowance')) for t in employee.helper_trip_ids if t in unpaid_helper_allowance)
                #
                # driver_paid_distance = sum(
                #     sum(t.mapped('driver_allowance')) for t in employee.driver_trip_ids if t in paid_driver_allowance)
                # helper_paid_distance = sum(
                #     sum(t.mapped('helper_allowance')) for t in employee.helper_trip_ids if t in paid_helper_allowance)

            employee.total_trip_count = len(all_trips)
            employee.total_compensation_earned = driver_unpaid_distance + helper_unpaid_distance
            employee.total_paid_allowance_earned = driver_paid_distance + helper_paid_distance

    @api.depends('driver_trip_ids.state', 'helper_trip_ids.state',
                 'driver_trip_ids.trip_stops.distance_covered', 'helper_trip_ids.trip_stops.distance_covered',
                 'driver_trip_ids.financial_status', 'helper_trip_ids.financial_status')
    def _compute_trip_details_old(self):
        """
        Calculates total trips, distances (paid and unpaid), and compensation
        for an employee based on the financial state of the trips.
        """
        for employee in self:
            all_trips = employee._get_all_trips()
            completed_trips = all_trips.filtered(lambda t: t.state in ('finished', 'aborted', 'awaiting_gross_weight'))

            # Separate completed trips into paid and unpaid categories
            paid_trips = completed_trips.filtered(lambda t: t.financial_status == 'paid')
            unpaid_trips = completed_trips.filtered(lambda t: t.financial_status != 'paid')

            # Calculate the total distance for each category
            paid_distance = sum(sum(t.mapped('distance_covered')) for t in paid_trips)
            unpaid_distance = sum(sum(t.mapped('distance_covered')) for t in unpaid_trips)

            # Fetch compensation rates from system parameters
            get_param = self.env['ir.config_parameter'].sudo().get_param
            driver_rate = float(get_param('fleet_trip.driver_per_km_compensation', 0.0))
            helper_rate = float(get_param('fleet_trip.helper_per_km_compensation', 0.0))

            # Calculate unpaid distance specifically for the employee's roles
            driver_unpaid_distance = sum(
                sum(t.mapped('distance_covered')) for t in employee.driver_trip_ids if t in unpaid_trips)
            helper_unpaid_distance = sum(
                sum(t.mapped('distance_covered')) for t in employee.helper_trip_ids if t in unpaid_trips)

            # Assign computed values to the fields
            employee.total_trip_count = len(all_trips)
            employee.total_paid_distance_completed = paid_distance
            employee.total_unpaid_distance_completed = unpaid_distance
            employee.total_compensation_earned = (driver_unpaid_distance * driver_rate) + (
                    helper_unpaid_distance * helper_rate)

    def action_view_all_trips(self):
        """
        This method is called by the smart button to show all trips for the employee.
        """
        self.ensure_one()
        all_trips = self._get_all_trips()

        return {
            'name': _('All Trips'),
            'type': 'ir.actions.act_window',
            'res_model': 'fleet.trip',
            'view_mode': 'list,form',
            'domain': [('id', 'in', all_trips.ids)],
            'context': {'default_employee_id': self.id}
        }
