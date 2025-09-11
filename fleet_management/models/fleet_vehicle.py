from email.policy import default

from odoo import models, fields, api, _
from datetime import date

class OperatingUnit(models.Model):
    _name = 'operating.unit'
    _description = 'Operating Unit'
    _parent_store = True  # To efficiently compute parent/child relationships
    name = fields.Char(string='Unit Name', index=True)
    code = fields.Char(string='Code')
    parent_id = fields.Many2one('operating.unit', string='Parent Unit', ondelete='cascade', index=True)
    child_ids = fields.One2many('operating.unit', 'parent_id', string='Sub-units')
    parent_path = fields.Char(index=True, unaccent=False)


class FleetVehicleGroup(models.Model):
    _name = 'fleet.vehicle.group'
    _description = 'Fleet Vehicle Group'
    name = fields.Char(string='Group Name')
    description = fields.Text(string='Description')


# class FleetVehicleModelBrand(models.Model):
#     _name = 'fleet.vehicle.model.brand'
#     _description = 'Vehicle Model Brand'
#     _order = 'name'
#     name = fields.Char(string='Brand Name')
#     image_128 = fields.Image("Image", max_width=128, max_height=128)  # Add this field


# class FleetVehicleModel(models.Model):
#     _name = 'fleet.vehicle.model'
#     _description = 'Fleet Vehicle Model'
#     _order = 'brand_id, name'
#     name = fields.Char(string='Model Name')
#     brand_id = fields.Many2one('fleet.vehicle.model.brand', string='Brand', ondelete='restrict')
#     display_name = fields.Char(string='Display Name', compute='_compute_display_name', store=True)
#     image_128 = fields.Image(related='brand_id.image_128', readonly=True)  # Add this field

    # @api.depends('name', 'brand_id.name')
    # def _compute_display_name(self):
    #     for record in self:
    #         if record.brand_id and record.name:
    #             record.display_name = f"{record.brand_id.name} / {record.name}"
    #         else:
    #             record.display_name = record.name

class VehicleChamber(models.Model):
    _name = 'vehicle.chamber'
    name = fields.Char(string='Chamber ID', required=True,default=lambda self: _("New"))

    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle')
    capacity = fields.Float(string='Capacity (Kg/Ltr/Persn)')
    type = fields.Selection([
        ('covered_van', 'Covered Van'),
        ('tanker', 'Tanker'),
        ('truck', 'Truck'),
        ('other', 'Other'),
    ], string='Body Type')
    previous_lock_number = fields.Char(string='Previous Lock Number')
    current_lock_number = fields.Char(string='Lock Number')

    @api.onchange('current_lock_number')
    def _onchange_current_lock_number(self):
        if self._origin.current_lock_number:
            self.previous_lock_number = self._origin.current_lock_number

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                company = self.env['res.company'].sudo().browse(vals.get('company_id')) or self.env.company
                prefix = ''.join(word[0] for word in company.name.split() if word).upper()
                seq = self.env['ir.sequence'].next_by_code('vehicle.chamber') or '00001'
                vals['name'] = f"CH-{prefix}-{seq}"
                return super().create(vals_list)

class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'

    image_128 = fields.Image(related='model_id.image_128', readonly=True)
    chamber_ids = fields.One2many('vehicle.chamber', 'vehicle_id', string='Chambers')
    helper_id = fields.Many2one('hr.employee', string='Helper')
    bdfp_driver_id = fields.Many2one('hr.employee', string='Driver')
    vehicle_code = fields.Char(string='Vehicle Code')
    operating_unit_id = fields.Many2one('operating.unit', string='Operating Unit')
    op_sub_unit_id = fields.Many2one('operating.unit', string='Op Sub-Unit')
    vehicle_group_id = fields.Many2one('fleet.vehicle.group', string='Veh. Group')
    manuf_year = fields.Integer(string='Manuf. Yr')
    reg_date = fields.Date(string='Reg. Date')
    vehicle_rcv_date = fields.Date(string='Veh Rcv Date')
    age = fields.Float(string='Age', compute='_compute_age', readonly=True, store=True) # Added store=True for efficiency
    engine_cc = fields.Float(string='Engine CC')
    fleet_body_type = fields.Selection([
        ('covered_van', 'Covered Van'),
        ('tanker', 'Tanker'),
        ('truck', 'Truck'),
        ('other', 'Other'),
    ], string='Body Type')
    ac_status = fields.Selection([
        ('ac', 'AC'),
        ('non_ac', 'Non-AC'),
    ], string='AC Status')
    capacity = fields.Float(string='Capacity (Kg/Ltr/Persn)')
    capacity_unit = fields.Selection([
        ('kg', 'Kg'),
        ('ltr', 'Liter'),
        ('person', 'Person'),
    ], string='Capacity Unit', default='ltr')
    fuel_type = fields.Selection( selection_add=[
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
        ('unavailable', 'Unavailable')
    ], string='Status', default='available')
    # trip_state = fields.Selection([
    #     ('ready', 'Ready for Trip'),
    #     ('in_trip', 'In Trip'),
    #     ('finished', 'Finished Trip'),
    # ], string='Trip Status', default='ready')
    idle_time = fields.Float(string='Idle Time', store=True)
    idle_time_start = fields.Datetime(string='Idle Time Start',default=fields.Datetime.now)
    # idle_time_end = fields.Datetime(string='Idle Time End')

    @api.depends('state')
    def _compute_idle_time(self):
        for vehicle in self:
            if vehicle.state == 'available':
                idle_time_start = fields.Datetime.now()
            elif vehicle.state != 'available':
                idle_time_start = vehicle.idle_time_start
            vehicle.idle_time = (fields.Datetime.now() - idle_time_start).total_seconds() / 3600.0



    @api.depends('manuf_year')
    def _compute_age(self):
        current_year = fields.Datetime.now().year
        for vehicle in self:
            if vehicle.manuf_year and vehicle.manuf_year > 0:
                vehicle.age = current_year - vehicle.manuf_year
            else:
                vehicle.age = 0.0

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