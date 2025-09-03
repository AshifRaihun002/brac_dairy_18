from odoo import models, fields


class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'

    # 基本字段
    vehicle_code = fields.Char(string='Vehicle Code', required=True)
    operating_unit_id = fields.Many2one('operating.unit', string='Operating Unit', required=True)
    op_sub_unit_id = fields.Many2one('operating.unit', string='Op Sub-Unit')
    vehicle_group_id = fields.Many2one('fleet.vehicle.group', string='Veh. Group', required=True)
    brand_model_id = fields.Many2one('fleet.vehicle.model', string='Brand & Model', required=True)
    manuf_year = fields.Integer(string='Manuf. Yr', required=True)
    reg_date = fields.Date(string='Reg. Date', required=True)
    vehicle_rcv_date = fields.Date(string='Veh Rcv Date', required=True)
    age = fields.Float(string='Age', compute='_compute_age', readonly=True)
    engine_cc = fields.Float(string='Engine CC')
    body_type = fields.Selection([
        ('covered_van', 'Covered Van'),
        ('tanker', 'Tanker'),
        ('truck', 'Truck'),
        ('other', 'Other'),
    ], string='Body Type', required=True)
    ac_status = fields.Selection([
        ('ac', 'AC'),
        ('non_ac', 'Non-AC'),
    ], string='AC Status')
    capacity = fields.Float(string='Capacity (Kg/Ltr/Persn)', required=True)
    capacity_unit = fields.Selection([
        ('kg', 'Kg'),
        ('ltr', 'Liter'),
        ('person', 'Person'),
    ], string='Capacity Unit', required=True, default='ltr')
    fuel_type = fields.Selection([
        ('diesel', 'Diesel'),
        ('petrol', 'Petrol'),
        ('cng', 'CNG'),
        ('electric', 'Electric'),
    ], string='Fuel Type', required=True)
    general_kpl = fields.Float(string='Genrl KPL')
    dhaka_kpl = fields.Float(string='Dhaka KPL')
    steering_sys = fields.Selection([
        ('power', 'Power'),
        ('manual', 'Manual'),
    ], string='Stearing Sys.')
    racking_sys = fields.Char(string='Racking Sys.')
    remarks = fields.Text(string='Remarks')

    # 合规日期字段
    fitness_expiry = fields.Date(string='Fitness Certificate Expiry')
    insurance_expiry = fields.Date(string='Insurance Expiry')
    pollution_expiry = fields.Date(string='Pollution Control Expiry')

    # 状态字段
    state = fields.Selection([
        ('available', 'Available'),
        ('in_trip', 'In Trip'),
        ('maintenance', 'Under Maintenance'),
        ('cleaning', 'Under Cleaning (CIP)'),
    ], string='Status', default='available')

    def _compute_age(self):
        for vehicle in self:
            if vehicle.manuf_year:
                vehicle.age = fields.Date.today().year - vehicle.manuf_year
            else:
                vehicle.age = 0.0