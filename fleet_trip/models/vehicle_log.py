from odoo import models, fields,api
from odoo.exceptions import UserError

class FleetVehicleLog(models.Model):
    _name = 'fleet.vehicle.log'
    _description = 'Fleet Vehicle Log'
    _order = 'timestamp desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Log ID',default ='New')
    trip_id = fields.Many2one('fleet.trip', string='Trip')
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle',related='trip_id.vehicle_id')
    location_id = fields.Many2one('res.company', string='Location',
                                  domain=['|', ('is_chilling_center', '=', True), ('is_factory', '=', True)])
    event_type = fields.Selection([
        ('gate_in', 'Gate In'),
        ('gate_out', 'Gate Out'),
        ('awaiting_gate_in', 'Awaiting for Gate In'),
        ('awaiting_gross_weight', 'Awaiting for Gross Weight'),
        ('awaiting_qc', 'Awaiting for QC'),
        ('awaiting_unloading', 'Awaiting for Unloading'),
        ('awaiting_tare_weight', 'Awaiting for Tare Weight'),
        ('awaiting_cip', 'Awaiting for CIP'),
        ('breakdown', 'Breakdown'),
        ('factory_out', 'Factory Gate Out'),
        ('factory_in', 'Factory Gate In'),
        ('fuel_in', 'Fuel Pump Entry'),
        ('fuel_out', 'Fuel Pump Exit'),
        ('workshop_in', 'Workshop Entry'),
        ('workshop_out', 'Workshop Exit'),
        ('extension', 'Trip Extended'),
        ('incident', 'Incident'),
        ('accident', 'Accident'),
        ('other', 'Other'),
        ('finished', 'Finished'),
        ('cancelled', 'Cancelled'),
        ('aborted', 'Aborted'),
    ], string='Event', required=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    timestamp = fields.Datetime(string='Timestamp', default=fields.Datetime.now)
    odometer_reading = fields.Float(string='Odometer Reading')
    remarks = fields.Text(string='Remarks')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('fleet.vehicle.log') or 'New'
        return super(FleetVehicleLog, self).create(vals_list)


    # @api.constrains('timestamp')
    # def _validate_trip_timestamp(self):
    #     for log in self:
    #         if log.timestamp and log.trip_id:
    #             if log.trip_id.trip_start_time and log.timestamp < log.trip_id.trip_start_time:
    #                 raise UserError("Timestamp cannot be before trip start time.")
    #             sorted_log = log.trip_id.trip_log_ids.filtered(lambda x: x.id!=log.id).sorted(key=lambda x: x.timestamp,reverse=True)
    #             if sorted_log and sorted_log[0].timestamp>log.timestamp :
    #                 raise UserError("Timestamp cannot be before previous log timestamp.")



    def _create_trip_log(self, trip_id, company_id, event_type, time_stamp=False, odometer=False, remarks=False):
        vehicel_log = self.create({
            'trip_id': trip_id,
            'company_id': company_id,
            'location_id': company_id,
            'event_type': event_type,
            'timestamp': time_stamp,
            'odometer_reading': odometer,
            'remarks': remarks,
        })
        return vehicel_log
