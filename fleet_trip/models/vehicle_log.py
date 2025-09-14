from odoo import models, fields


class FleetVehicleLog(models.Model):
    _name = 'fleet.vehicle.log'
    _description = 'Fleet Vehicle Log'
    _order = 'timestamp desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    trip_id = fields.Many2one('fleet.trip', string='Trip', required=True)
    location_id = fields.Many2one('res.company', string='Location', 
                                  domain=['|', ('is_chilling_center', '=', True), ('is_factory', '=', True)])
    event_type = fields.Selection([
        ('gate_in', 'Gate In'),
        ('gate_out', 'Gate Out'),
        ('awaiting_gate_in', 'Awaiting for Gate In'),
        ('awaiting_gross_weight', 'Awaiting for Gross Weight'),
        ('awaiting_qc', 'Awaiting for QC'),
        ('awaiting_unloading', 'Awaiting for Unloading'),
        ('awaiting_cip', 'Awaiting for CIP'),
        ('breakdown', 'Breakdown'),
        ('accident', 'Accident'),
        ('factory_out', 'Factory Gate Out'),
        ('factory_in', 'Factory Gate In'),
        ('fuel_in', 'Fuel Pump Entry'),
        ('fuel_out', 'Fuel Pump Exit'),
        ('workshop_in', 'Workshop Entry'),
        ('workshop_out', 'Workshop Exit'),
        ('extension', 'Trip Extended'),
        ('other', 'Other'),
    ], string='Event', required=True)
    company_id = fields.Many2one('res.company', string='Company',default=lambda self: self.env.company)
    timestamp = fields.Datetime(string='Timestamp',  default=fields.Datetime.now)
    odometer_reading = fields.Float(string='Odometer Reading')
    remarks = fields.Text(string='Remarks')