from odoo import models, fields, api, _
from odoo.exceptions import UserError

class TransportRequisition(models.Model):
    _name = 'transport.requisition'
    _description = 'Transport Requisition'

    name = fields.Char(string='Requisition ID',  readonly=True, default='New')
    chilling_center_id = fields.Many2one('res.company', string='Chilling Center', required=True)
    vehicle_type = fields.Selection([
        ('covered_van', 'Covered Van'),
        ('tanker', 'Tanker'),
        ('truck', 'Truck'),
        ('other', 'Other'),
    ], string='Vehicle Type')
    load_weight = fields.Float(string='Load Weight (KG)')
    load_volume = fields.Float(string='Load Volume (Ltr)')
    load_person = fields.Float(string='Load Person')



class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    is_driver = fields.Boolean(string="Is Driver")

class FleetTrip(models.Model):
    _name = 'fleet.trip'
    _description = 'Fleet Trip'
    _order = 'starting_date desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Trip ID',  readonly=True, default='New', copy=False)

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
    requisition_ids = fields.Many2many('transport.requisition', string='Requisition(s)')
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle',  tracking=True,
                                 domain="[('state', '=', 'available')]")
    driver_id = fields.Many2one('hr.employee', string='Driver',  tracking=True,
                                domain=[('is_driver', '=', True), ('driver_status', '=', 'available')])
    helper_id = fields.Many2one('hr.employee', string='Helper', tracking=True,
                                domain=[('is_helper', '=', True), ('driver_status', '=', 'available')])
    start_location_id = fields.Many2one('res.company', string='Start Point', help="Starting point of the trip")
    route_ids = fields.Many2many('fleet.route', string='Route(s)')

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
    ], string='Distance Type',  default='short_haul')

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

    def _create_trip_log(self, event_type, odometer=False):
        """Helper method to create a trip log entry."""
        self.ensure_one()
        odometer_reading = odometer or (
            self.starting_odometer if event_type == 'factory_out' else self.ending_odometer if event_type == 'factory_in' else 0)
        self.env['fleet.vehicle.log'].create({
            'trip_id': self.id,
            'event_type': event_type,
            'timestamp': fields.Datetime.now(),
            'odometer_reading': odometer_reading,
        })

    # --- Action Buttons ---
    def action_confirm(self):
        self.write({'state': 'confirmed'})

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
        self._create_trip_log('factory_out')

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
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            vals['name'] = self.env['ir.sequence'].next_by_code('fleet.trip') or 'New'
        return super(FleetTrip, self).create(vals)

    # def action_open_extend_wizard(self):
    #     """
    #     Opens the wizard to add new requisitions to the current trip.
    #     """
    #     self.ensure_one()
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'name': _('Extend Trip'),
    #         'res_model': 'fleet.trip.extend.wizard',
    #         'view_mode': 'form',
    #         'target': 'new',
    #         'context': {
    #             'default_trip_id': self.id,
    #         }
    #     }
