from odoo import models, fields


class FleetVehicleLog(models.Model):
    _name = 'fleet.vehicle.log'
    _description = 'Fleet Vehicle Log'
    _order = 'timestamp desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    trip_id = fields.Many2one('fleet.trip', string='Trip', required=True)
    location_id = fields.Many2one('res.company', string='Location', required=True,
                                  domain=['|', ('is_chilling_center', '=', True), ('is_factory', '=', True)])
    event = fields.Selection([
        ('gate_in', 'Gate In'),
        ('gate_out', 'Gate Out'),
        ('start_loading', 'Start Loading'),
        ('finish_loading', 'Finish Loading'),
        ('start_unloading', 'Start Unloading'),
        ('finish_unloading', 'Finish Unloading'),
        ('breakdown', 'Breakdown'),
        ('accident', 'Accident'),
        ('other', 'Other'),
    ], string='Event', required=True)
    timestamp = fields.Datetime(string='Timestamp', required=True, default=fields.Datetime.now)
    odometer_reading = fields.Float(string='Odometer Reading')
    remarks = fields.Text(string='Remarks')