from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from collections import defaultdict





class ResCompany(models.Model):
    _inherit = 'res.company'

    trip_id = fields.Many2one('fleet.route', string='Route')


class TripRequisitionLine(models.Model):
    _name = 'trip.requisition.line'
    _description = 'Trip Requisition Line'
    trip_sequence = fields.Char(string='Trip Sequence', default=1)
    trip_id = fields.Many2one('fleet.trip', string='Trip',readonly=True)
    requisition_id = fields.Many2one('milk.tanker.requisition', string='Requisition',domain="[('trip_id', '!=', trip_id)]")
    company_id = fields.Many2one('res.company', string='Center', related='requisition_id.company_id', store=True)
    route_id = fields.Many2one('fleet.route', string='Route', related='company_id.route_id', store=True)
    # area_id = fields.Many2one('res.company', string='Area', related='company_id.area_id')
    # region_id = fields.Many2one('res.company', string='Region', related='company_id.region_id')


class TransportRequisition(models.Model):
    _inherit = 'milk.tanker.requisition'
    _description = 'Transport Requisition'


    trip_id = fields.Many2one('fleet.trip', string='Trip')
    route_id = fields.Many2one('fleet.route', string='Route', related='company_id.route_id', store=True)
    area_id = fields.Many2one('res.company', string='Area', related='company_id.area_id')
    region_id = fields.Many2one('res.company', string='Region', related='company_id.region_id')

    # in your models/milk_tanker_requisition.py

    def action_create_trip_from_selection(self):
        """
        UPDATED: Server action method to create draft trips.
        This version creates 'trip.requisition.line' records to link
        the requisitions to the new trip.
        """
        if not self:
            raise UserError(_("No requisitions selected."))

        # --- Validation ---
        # if any(self.env['trip.requisition.line'].search([('requisition_id', 'in', self.ids)], limit=1)):
        #     raise UserError(_("One or more selected requisitions are already assigned to a trip."))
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
            trip_vals['start_location_id'] = unique_routes[0].start_location_id.id if unique_routes[0].start_location_id else False
            trip_vals['ending_location_id'] = unique_routes[0].end_location_id.id if unique_routes[0].end_location_id else False
            trip_vals['vehicle_id'] = unique_routes[0].default_vehicle_id.id if unique_routes[0].default_vehicle_id else False
            trip_vals['driver_id'] = unique_routes[0].default_bdfp_driver_id.id if unique_routes[0].default_bdfp_driver_id else False

        trip = self.env['fleet.trip'].create(trip_vals)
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

    route_id = fields.Many2one('fleet.route', string='Route', related='to_company_id.route_id')
    area_id = fields.Many2one('area.area', string='Area', related='to_company_id.area_id')
    region_id = fields.Many2one('region.region', string='Region', related='to_company_id.region_id')



class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    is_driver = fields.Boolean(string="Is Driver")

class FleetTrip(models.Model):
    _name = 'fleet.trip'
    _description = 'Fleet Trip'
    _order = 'starting_date desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Trip ID', readonly=True, default='New', copy=False)

    # Improvised state machine to match the process description
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('at_factory', 'At Factory'),
        ('in_progress', 'In Progress'),
        ('awaiting_gate_in', 'Awaiting for Gate In'),
        ('awaiting_gross_weight', 'Awaiting for Gross Weight'),
        ('awaiting_qc', 'Awaiting for QC'),
        ('awaiting_unloading', 'Awaiting for Unloading'),
        ('awaiting_cip', 'Awaiting for CIP'),
        ('finished', 'Finished'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', readonly=True, tracking=True)

    # --- Core Trip Information ---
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

    chilling_center_ids = fields.Many2many(
        'res.company',
        string='Chilling Center(s)',
        compute='_compute_trip_locations',
        store=True
    )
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

    @api.depends('trip_requisition_ids.requisition_id','trip_requisition_ids.trip_sequence')
    def _compute_requisition_ids(self):
        """Computes the related requisitions for easy access."""
        for trip in self:
            # trip.trip_requisition_ids = trip.trip_requisition_ids.sorted(key=lambda req: req.trip_sequence).mapped('requisition_id')
            trip.requisition_ids = trip.trip_requisition_ids.sorted(key=lambda req: req.trip_sequence).mapped('requisition_id')

    @api.depends('trip_requisition_ids.trip_sequence','trip_requisition_ids.company_id', 'trip_requisition_ids.route_id')
    def _compute_trip_locations(self):
        """
        CORRECTED: This compute method now ONLY calculates and sets field values.
        It does NOT have side effects like creating records.
        """
        for trip in self:
            reqs = trip.trip_requisition_ids.sorted(key=lambda req: req.trip_sequence)
            centers = reqs.mapped('company_id')
            trip.chilling_center_ids = [(6, 0, centers.ids)]
            trip.route_ids = [(6, 0, centers.mapped('route_id').ids)]


    # @api.depends('trip_requisition_ids')
    # def _compute_chilling_center_ids(self):
    #     for record in self:
    #         record.chilling_center_ids = record.trip_requisition_ids.mapped('company_id')
    #         record.route_ids = record.chilling_center_ids.mapped('route_id')
    #         sorted_lines = record.chilling_center_ids
    #         stops_to_create = []
    #         for i in range(len(sorted_lines) - 1):
    #             if i == 0:
    #                 from_center = self.start_location_id
    #                 to_center = sorted_lines[0].id
    #             elif i == len(sorted_lines) - 1:
    #                 from_center = sorted_lines[i].id
    #                 to_center = self.ending_location_id
    #             else:
    #                 from_center = sorted_lines[i].id
    #                 to_center = sorted_lines[i + 1].id
    #
    #             stops_to_create.append({
    #                 'trip_id': record.id,
    #                 'sequence': i + 1,
    #                 'from_company_id': from_center.id,
    #                 'to_company_id': to_center.id,
    #                 'distance_covered': 0,  # User must fill this in later
    #                 'time_elapsed': 0,  # User must fill this in later
    #             })
    #
    #         if stops_to_create:
    #             self.env['fleet.trip.stop'].create(stops_to_create)

    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle', tracking=True,
                                 domain="[('state', '=', 'available')]")
    driver_id = fields.Many2one('hr.employee', string='Driver', tracking=True,
                                domain=[('driver_designation', '=', 'driver'), ('driver_status', '=', 'available')])
    helper_id = fields.Many2one('hr.employee', string='Helper', tracking=True,
                                domain=[('driver_designation', '=', 'helper'), ('driver_status', '=', 'available')])
    start_location_id = fields.Many2one('res.company', string='Start Point', help="Starting point of the trip")
    # route_ids = fields.Many2many('fleet.route', string='Route(s)')
    # starting_factory_id = fields.Many2one('res.company', string='Starting Factory', help="Starting factory of the trip")
    ending_location_id = fields.Many2one('res.company', string='Ending Point', help="Ending point of the trip")

    # --- Trip Classification (from requirements) ---
    trip_type = fields.Selection([
        ('milk_collection', 'Milk Collection'),
        ('product_delivery', 'Product Delivery'),
        ('staff_transport', 'Staff Transport'),
        ('maintenance', 'Maintenance'),
        ('other', 'Other'),
    ], string='Trip Type', default='milk_collection', required=True)
    movement_type = fields.Selection([
        ('outstation', 'Outstation'),
        ('local', 'Local'),
    ], string='Movement Type', default='local', required=True)
    distance_type = fields.Selection([
        ('short_haul', 'Short Haul'),
        ('long_haul', 'Long Haul'),
    ], string='Distance Type', default='short_haul')

    # --- Load Information (from requirements) ---
    item_type = fields.Selection([
        ('raw_milk', 'Raw Milk'),
        ('finished_goods', 'Finished Goods'),
        ('personnel', 'Personnel'),
        ('equipment', 'Equipment'),
        ('other', 'Other'),
    ], string='Item Type')
    item_quantity = fields.Float(string='Quantity')
    item_value = fields.Float(string='Value', help="Monetary value of the items being transported.")

    # --- Timestamps & Odometer Readings ---
    starting_date = fields.Datetime(string='Planned Start Time')
    ending_date = fields.Datetime(string='Planned End Time')
    trip_start_time = fields.Datetime(string='Actual Trip Start Time', readonly=True)
    factory_gate_out_time = fields.Datetime(string='Factory Gate Out Time', readonly=True)
    trip_end_time = fields.Datetime(string='Actual Trip End Time', readonly=True)

    starting_odometer = fields.Float(string='Starting Odometer', help="Odometer reading at the start of the trip.")
    ending_odometer = fields.Float(string='Ending Odometer', help="Odometer reading at the end of the trip.")

    # --- Logs and Extensions ---
    trip_log_ids = fields.One2many('fleet.vehicle.log', 'trip_id', string='Trip Logs')

    # delivery_ids = fields.One2many('fleet.trip.deliveries', 'trip_id', string='Milk Deliveries')
    # incident_ids = fields.One2many('fleet.trip.incident', 'trip_id', string='Incidents')

    def _create_trip_log(self, company_id, event_type, odometer=False):
        """Helper method to create a trip log entry."""
        self.ensure_one()
        # odometer_reading = odometer or (
        #     self.starting_odometer if event_type == 'factory_out' else self.ending_odometer if event_type == 'factory_in' else 0)
        self.env['fleet.vehicle.log'].create({
            'trip_id': self.id,
            'event_type': event_type,
            'timestamp': fields.Datetime.now(),
            'company_id': company_id,
            'odometer_reading': odometer,
        })

    # --- Action Buttons ---
    def action_confirm(self):
        route_sudo = self.env['fleet.route'].sudo()
        for trip in self:
            if trip.chilling_center_ids and trip.start_location_id and trip.ending_location_id:
                chilling_center_ids = set(trip.trip_requisition_ids.mapped('company_id').ids)

                # Find if an existing route already covers all these chilling centers
                existing_route_found = False
                if chilling_center_ids:
                    all_routes = route_sudo.search([])
                    for route in all_routes:
                        route_chilling_center_ids = set(route.chilling_center_ids.mapped('id'))

                        if chilling_center_ids.issubset(route_chilling_center_ids):
                            existing_route_found = True
                            break
                if not existing_route_found and len(trip.route_ids) > 1:
                    # stops_in_order_for_route = trip.trip_requisition_ids.mapped('company_id')
                    # all_locations_for_route = [trip.start_location_id] + list(stops_in_order_for_route) + [
                    #     trip.ending_location_id]
                    all_ccs = trip.chilling_center_ids
                    route_stops_vals = []
                    for i in range(len(all_ccs) - 1):
                        route_stops_vals.append((0, 0, {
                            'sequence': i + 1,
                            'from_company_id': all_ccs[i].id,
                            'to_company_id': all_ccs[i + 1].id,
                        }))

                    if route_stops_vals:
                        new_subroute = self.env['fleet.route'].create({
                            'route_name': f"Ad-hoc Route from {trip.name}",
                            'active': False,  # Created as inactive for review
                            'start_location_id': trip.start_location_id.id,
                            'end_location_id': trip.ending_location_id.id,
                            'stop_ids': route_stops_vals,
                            'company_id': trip.driver_id.company_id.id if trip.driver_id else self.env.company.id,
                        })
                        trip.write({'subroute_id': new_subroute.id})
                else:
                    if trip.route_ids:
                        trip.write({'subroute_id': trip.route_ids[0].id})
                # Assuming chilling centers are intermediate stops.
                # You may need to add sorting logic here based on the route sequence.

                stops_in_order = trip.chilling_center_ids

                all_locations = [trip.start_location_id] + list(stops_in_order) + [trip.ending_location_id]

                stops_vals = []
                for i in range(len(all_locations) - 1):
                    stops_vals.append((0, 0, {
                        'from_company_id': all_locations[i].id,
                        'to_company_id': all_locations[i + 1].id,
                    }))

                if stops_vals:
                    # Use write to add the stops to the newly created trip
                    trip.write({'trip_stops': stops_vals})
            trip.write({'state': 'confirmed'})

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
        self._create_trip_log(company_id=self.start_location_id, event_type='factory_out')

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

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('fleet.trip') or 'New'

        return super(FleetTrip, self).create(vals_list)
        # trips = super(FleetTrip, self).create(vals_list)
        # return trips


        # if vals.get('name', 'New') == 'New':
        #     vals['name'] = self.env['ir.sequence'].next_by_code('fleet.trip') or 'New'
        # return super(FleetTrip, self).create(vals)

    def action_open_extend_wizard(self):
        """
        Opens the wizard to add new requisitions to the current trip.
        """
        self.ensure_one()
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
