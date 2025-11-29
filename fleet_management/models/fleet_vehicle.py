from email.policy import default
from odoo import models, fields, api, _
from datetime import date, timedelta


class OperatingUnit(models.Model):
    _name = 'operating.unit'
    _description = 'Operating Unit'
    _parent_store = True  # To efficiently compute parent/child relationships
    name = fields.Char(string='Unit Name', index=True)
    code = fields.Char(string='Code')
    parent_id = fields.Many2one('operating.unit', string='Parent Unit', ondelete='cascade', index=True)
    child_ids = fields.One2many('operating.unit', 'parent_id', string='Sub-units')
    parent_path = fields.Char(index=True)


class FleetVehicleGroup(models.Model):
    _name = 'fleet.vehicle.group'
    _description = 'Fleet Vehicle Group'
    name = fields.Char(string='Group Name')
    description = fields.Text(string='Description')


class FleetAttachments(models.Model):
    _name = 'fleet.attachments'
    _description = 'Fleet Attachments'

    name = fields.Char(string='Attachment Name')
    description = fields.Text(string='Description')
    attachment_data = fields.Binary(string='Attachment Data')
    start_date = fields.Date(string='Start Date')
    expiry_date = fields.Date(string='Expiry Date', default=fields.Date.today)
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle')


class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'
    _rec_names_search = ['name', 'vehicle_code']


    _sql_constraints = [
        ('vehicle_code_unique', 'unique(vehicle_code)', 'Vehicle Code must be unique!'),
    ]

    image_128 = fields.Image(related='model_id.image_128', readonly=True)
    # chamber_ids = fields.One2many('vehicle.chamber', 'vehicle_id', string='Chambers')
    helper_id = fields.Many2one('hr.employee', string='Helper')
    bdfp_driver_id = fields.Many2one('hr.employee', string='Driver.')
    vehicle_code = fields.Char(string='Vehicle Code')
    operating_unit_id = fields.Many2one('operating.unit', string='Operating Unit')
    op_sub_unit_id = fields.Many2one('operating.unit', string='Op Sub-Unit')
    vehicle_group_id = fields.Many2one('fleet.vehicle.group', string='Veh. Group')
    reg_date = fields.Date(string='Reg. Date')
    manuf_year = fields.Char(string='Manuf. Yr', compute='_compute_manuf_year', store=True)
    age = fields.Float(string='Age', compute='_compute_manuf_year', readonly=True, store=True)

    @api.depends('reg_date')
    def _compute_manuf_year(self):
        current_year = fields.Datetime.now().year
        for vehicle in self:
            if vehicle.reg_date:
                vehicle.manuf_year = str(vehicle.reg_date.year)

                vehicle.age = (fields.Datetime.now().date() - vehicle.reg_date).days / 365
            else:
                vehicle.manuf_year = '0'
                vehicle.age = 0

    vehicle_rcv_date = fields.Date(string='Veh Rcv Date')
    engine_cc = fields.Float(string='Engine CC')
    fleet_body_type = fields.Selection([
        ('covered_van', 'Covered Van'),
        ('tanker', 'Milk Tanker'),
        ('truck', 'Truck'),
        ('other', 'Other'),
    ], string='Body Type')
    ac_status = fields.Selection([
        ('ac', 'AC'),
        ('non_ac', 'Non-AC'),
        ('n/a', 'N/A')
    ], string='AC Status')
    capacity = fields.Float(string='Capacity (Kg/Ltr/Persn)', compute='_compute_capacity')

    @api.depends('fc_capacity', 'mc_capacity', 'rc_capacity')
    def _compute_capacity(self):
        for vehicle in self:
            vehicle.capacity = vehicle.fc_capacity + vehicle.mc_capacity + vehicle.rc_capacity

    capacity_unit = fields.Selection([
        ('kg', 'Kg'),
        ('ltr', 'Liter'),
        ('person', 'Person'),
    ], string='Capacity Unit', default='ltr')
    fuel_type = fields.Selection(selection_add=[
        ('diesel', 'Diesel'),
        ('petrol', 'Petrol'),
        ('cng', 'CNG'),
        ('electric', 'Electric'),
    ])
    general_kpl = fields.Float(string='Genrl KPL')
    dhaka_kpl = fields.Float(string='Dhaka KPL')
    steering_sys = fields.Selection([
        ('power', 'Power'),
        ('manual', 'Manual'),
    ], string='Stearing Sys.')
    racking_sys = fields.Char(string='Racking Sys.')
    remarks = fields.Text(string='Remarks')
    fitness_expiry = fields.Date(string='Fitness Certificate Expiry')
    insurance_expiry = fields.Date(string='Insurance Expiry')
    pollution_expiry = fields.Date(string='Pollution Control Expiry')
    #
    # state = fields.Selection([
    #     ('available', 'Ready for Trip'),
    #     ('in_trip', 'In Trip'),
    #     ('awaiting_gate_in','Awaiting for Gate In'),
    #     ('awaiting_gross_weight','Awaiting for Gross Weight'),
    #     ('awaiting_qc','Awaiting for QC'),
    #     ('awaiting_unloading','Awaiting for Unloading'),
    #     ('awaiting_cip','Awaiting for CIP'),
    # ], string='Status', default='available')

    state = fields.Selection([
        ('available', 'Ready for Trip'),
        ('in_trip', 'In Trip'),
        ('in_breakdown', 'In Breakdown'),
        ('awaiting_gross_weight', 'Awaiting for Gross Weight'),
        ('awaiting_qc', 'Awaiting for QC'),
        ('awaiting_unloading', 'Awaiting for Unloading'),
        ('awaiting_tare_weight', 'Awaiting for Tare Weight'),
        ('awaiting_cip', 'Awaiting for CIP'),
        ('unavailable', 'Unavailable')
    ], string='Status', default='available')
    # trip_state = fields.Selection([
    #     ('ready', 'Ready for Trip'),
    #     ('in_trip', 'In Trip'),
    #     ('finished', 'Finished Trip'),
    # ], string='Trip Status', default='ready')
    idle_time = fields.Float(string='Idle Time', store=True)
    idle_time_start = fields.Datetime(string='Idle Time Start', default=fields.Datetime.now)
    # idle_time_end = fields.Datetime(string='Idle Time End')

    outlet_lock_number = fields.Char(string='Outlet Lock Number')
    outlet_lock_number_prev = fields.Char(string='Previous Outlet Lock Number')

    fc_capacity = fields.Float(string='First Chamber Capacity')
    mc_capacity = fields.Float(string='Middle Chamber Capacity')
    rc_capacity = fields.Float(string='Rear Chamber Capacity')

    fc_occupied = fields.Float(string='First Chamber Occupied', default=0.0)
    mc_occupied = fields.Float(string='Middle Chamber Occupied', default=0.0)
    rc_occupied = fields.Float(string='Rear Chamber Occupied', default=0.0)

    fc_remaining = fields.Float(string='First Chamber Remaining', compute='_compute_fc_remaining')
    mc_remaining = fields.Float(string='Middle Chamber Remaining', compute='_compute_mc_remaining')
    rc_remaining = fields.Float(string='Rear Chamber Remaining', compute='_compute_rc_remaining')

    fleet_attachments = fields.One2many('fleet.attachments', 'vehicle_id', string='Attachments')
    near_expire_attachments = fields.Many2many('fleet.attachments', 'fleet_vehicle_near_expire_attachment_rel',
                                               string='Near Expire Attachments')
    is_any_attachment_expire = fields.Boolean(string='Any Attachment Expire',
                                              compute='_compute_is_any_attachment_expire')
    is_notified = fields.Boolean(string='Notified', default=False)

    @api.depends('fleet_attachments.expiry_date')
    def _compute_is_any_attachment_expire(self):
        for vehicle in self:
            vehicle.is_any_attachment_expire = False
            if not vehicle.fleet_attachments:
                continue
            vehicle.near_expire_attachments = vehicle.fleet_attachments.filtered(
                lambda x: x.expiry_date < (fields.Date.today() + timedelta(days=15)))
            vehicle.is_any_attachment_expire = any(vehicle.near_expire_attachments)
            # vehicle._cron_send_notification_expiry_message()

            #     vehicle.activity_schedule(
            #         'mail.activity_data_todo',  # Or another activity type's external ID
            #         summary='Check expiry Date',
            #         note=f'Please check the expiry date of attachments of vehicle{vehicle.vehicle_code}.',
            #         date_deadline=fields.Date.today(),
            #         user_id=self.env.user.id,
            #     )
            #     vehicle.is_notified = True

    def _cron_send_notification_expiry_message(self):
        for vehicle in self:
            if vehicle.is_any_attachment_expire:
                if vehicle.is_notified:
                    continue
                vehicle.message_post(
                    body=_(f"Please check the expiry date of attachments of vehicle{vehicle.vehicle_code}."),
                    subject=_("Expire Attachment Notification"),
                    message_type="notification",   # Usually log a note/internal comment
                )

                vehicle.is_notified = True

    @api.depends('name', 'vehicle_code','capacity')
    def _compute_display_name(self):
        for record in self:
            name_parts = [record.name or '']
            if record.vehicle_code:
                name_parts.append(f"-[{record.vehicle_code}]")
            if record.capacity:
                name_parts.append(f"-({record.capacity})")
            record.display_name = ' '.join(name_parts)

    @api.depends('fc_capacity', 'fc_occupied')
    def _compute_fc_remaining(self):
        for vehicle in self:
            vehicle.fc_remaining = vehicle.fc_capacity - vehicle.fc_occupied

    @api.depends('mc_capacity', 'mc_occupied')
    def _compute_mc_remaining(self):
        for vehicle in self:
            vehicle.mc_remaining = vehicle.mc_capacity - vehicle.mc_occupied

    @api.depends('rc_capacity', 'rc_occupied')
    def _compute_rc_remaining(self):
        for vehicle in self:
            vehicle.rc_remaining = vehicle.rc_capacity - vehicle.rc_occupied

    fc_current_lock_number = fields.Char(string='First Chamber Current Lock Number')
    mc_current_lock_number = fields.Char(string='Middle Chamber Current Lock Number')
    rc_current_lock_number = fields.Char(string='Rear Chamber Current Lock Number')

    fc_previous_lock_number = fields.Char(string='First Chamber Previous Lock Number')
    mc_previous_lock_number = fields.Char(string='Middle Chamber Previous Lock Number')
    rc_previous_lock_number = fields.Char(string='Rear Chamber Previous Lock Number')

    @api.onchange('fc_current_lock_number', 'mc_current_lock_number', 'rc_current_lock_number', 'outlet_lock_number')
    def _onchange_current_lock_number(self):
        if self._origin.fc_current_lock_number:
            self.fc_previous_lock_number = self._origin.fc_current_lock_number
        if self._origin.mc_current_lock_number:
            self.mc_previous_lock_number = self._origin.mc_current_lock_number
        if self._origin.rc_current_lock_number:
            self.rc_previous_lock_number = self._origin.rc_current_lock_number
        if self._origin.outlet_lock_number:
            self.outlet_lock_number_prev = self._origin.outlet_lock_number

    @api.depends('state')
    def _compute_idle_time(self):
        for vehicle in self:
            if vehicle.state == 'available':
                idle_time_start = fields.Datetime.now()
            elif vehicle.state != 'available':
                idle_time_start = vehicle.idle_time_start
            vehicle.idle_time = (fields.Datetime.now() - idle_time_start).total_seconds() / 3600.0

    # @api.depends('manuf_year')
    # def _compute_age(self):
    #     current_year = fields.Datetime.now().year
    #     for vehicle in self:
    #         if vehicle.manuf_year and vehicle.manuf_year > 0:
    #             vehicle.age = current_year - vehicle.manuf_year
    #         else:
    #             vehicle.age = 0.0

    # Override create and write methods to handle model_id
    # @api.model_create_multi
    # def create(self, vals_list):
    #     vehicles = super(FleetVehicle, self).create(vals_list)
    #     for vehicle in vehicles:
    #         if vehicle.brand_model_id:
    #             model_id = vehicle._get_model_id()
    #             if model_id:
    #                 vehicle.write({'model_id': model_id})
    #     return vehicles
    #
    # def write(self, vals):
    #     result = super(FleetVehicle, self).write(vals)
    #     if 'brand_model_id' in vals:
    #         for vehicle in self:
    #             model_id = vehicle._get_model_id()
    #             if model_id:
    #                 vehicle.write({'model_id': model_id})
    #     return result
