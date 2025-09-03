from odoo import models, fields, api


class FleetTrip(models.Model):
    _name = 'fleet.trip'
    _description = 'Fleet Trip'
    _order = 'starting_date desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Trip ID', required=True, readonly=True, default='New')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('in_progress', 'In Progress'),
        ('finished', 'Finished'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', readonly=True)

    # 关联字段
    requisition_ids = fields.Many2many('transport.requisition', string='Requisition(s)')
    route_id = fields.Many2one('fleet.route', string='Route')
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle ID', required=True)
    vehicle_type = fields.Char(related='vehicle_id.body_type', readonly=True)
    driver_id = fields.Many2one('res.partner', string='Driver', required=True,
                                domain=[('is_driver', '=', True), ('driver_status', '=', 'available')])
    helper_id = fields.Many2one('res.partner', string='Helper',
                                domain=[('is_helper', '=', True), ('driver_status', '=', 'available')])

    # 行程详情
    allocation_type = fields.Selection([
        ('manual', 'Manual'),
        ('system_suggested', 'System Suggested'),
    ], string='Allocation Type', default='manual')
    starting_date = fields.Datetime(string='Starting Date & Time')
    ending_date = fields.Datetime(string='Ending Date & Time')
    trip_type = fields.Selection([
        ('milk_collection', 'Milk Collection'),
        ('staff_transport', 'Staff Transport'),
        ('maintenance', 'Maintenance'),
        ('other', 'Other'),
    ], string='Trip Type', default='milk_collection')
    movement_type = fields.Selection([
        ('outstation', 'Outstation'),
        ('local', 'Local'),
    ], string='Movement Type', default='local')
    is_route_based = fields.Boolean(string='Is Route Based', default=True)
    extension_datetime = fields.Datetime(string='Extension Datetime')
    starting_odometer = fields.Float(string='Starting Odoo Meter')
    ending_odometer = fields.Float(string='Ending Odoo Meter')

    # 日志和交付记录
    log_ids = fields.One2many('fleet.vehicle.log', 'trip_id', string='Trip Logs')
    delivery_ids = fields.One2many('fleet.trip.deliveries', 'trip_id', string='Milk Deliveries')
    incident_ids = fields.One2many('fleet.trip.incident', 'trip_id', string='Incidents')

    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            vals['name'] = self.env['ir.sequence'].next_by_code('fleet.trip') or 'New'
        return super(FleetTrip, self).create(vals)

    def action_confirm(self):
        self.write({'state': 'confirmed'})
        # 更新车辆和司机状态
        if self.vehicle_id:
            self.vehicle_id.write({'state': 'in_trip'})
        if self.driver_id:
            self.driver_id.write({'driver_status': 'in_trip'})
        if self.helper_id:
            self.helper_id.write({'driver_status': 'in_trip'})

    def action_start(self):
        self.write({'state': 'in_progress', 'starting_date': fields.Datetime.now()})

    def action_gate_out(self):
        self.write({'state': 'in_progress'})
        # 创建出门日志
        self.env['fleet.vehicle.log'].create({
            'trip_id': self.id,
            'location_id': self.env.company.id,
            'event': 'gate_out',
            'timestamp': fields.Datetime.now(),
            'odometer_reading': self.starting_odometer,
        })

    def action_gate_in(self):
        self.write({'state': 'finished', 'ending_date': fields.Datetime.now()})
        # 创建进门日志
        self.env['fleet.vehicle.log'].create({
            'trip_id': self.id,
            'location_id': self.env.company.id,
            'event': 'gate_in',
            'timestamp': fields.Datetime.now(),
            'odometer_reading': self.ending_odometer,
        })
        # 更新车辆和司机状态
        if self.vehicle_id:
            self.vehicle_id.write({'state': 'available'})
        if self.driver_id:
            self.driver_id.write({'driver_status': 'available'})
        if self.helper_id:
            self.helper_id.write({'driver_status': 'available'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})
        # 更新车辆和司机状态
        if self.vehicle_id:
            self.vehicle_id.write({'state': 'available'})
        if self.driver_id:
            self.driver_id.write({'driver_status': 'available'})
        if self.helper_id:
            self.helper_id.write({'driver_status': 'available'})