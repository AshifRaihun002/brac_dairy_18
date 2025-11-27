from odoo import models, fields, api, _
from odoo.exceptions import UserError

class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'

    cip_count = fields.Integer(compute='_compute_cip_count', string='CIP Records')
    last_cip_time = fields.Datetime('Last CIP Time', readonly=True)
    last_cip_id = fields.Many2one('fleet.cip', 'Last CIP', readonly=True)
    time_since_last_cip = fields.Float('Hours Since Last CIP', compute='_compute_time_since_last_cip', store=True)
    cip_status = fields.Selection([
        ('clean', 'Clean'),
        ('requires_sterilization', 'Requires Sterilization'),
        ('requires_full_cip', 'Requires Full CIP'),
        ('unknown', 'Unknown')
    ], string='CIP Status', default='unknown', compute='_compute_cip_status', store=True)

    @api.depends('last_cip_time')
    def _compute_time_since_last_cip(self):
        now = fields.Datetime.now()
        for vehicle in self:
            if vehicle.last_cip_time:
                delta = now - fields.Datetime.from_string(vehicle.last_cip_time)
                vehicle.time_since_last_cip = delta.total_seconds() / 3600  # Convert to hours
            else:
                vehicle.time_since_last_cip = 0.0

    @api.depends('time_since_last_cip')
    def _compute_cip_status(self):
        for vehicle in self:
            if not vehicle.time_since_last_cip:
                vehicle.cip_status = 'unknown'
            elif vehicle.time_since_last_cip < 24:
                vehicle.cip_status = 'clean'
            elif 24 <= vehicle.time_since_last_cip < 48:
                vehicle.cip_status = 'requires_sterilization'
            else:
                vehicle.cip_status = 'requires_full_cip'

    def _compute_cip_count(self):
        cip_data = self.env['fleet.cip'].read_group(
            [('vehicle_id', 'in', self.ids)],
            ['vehicle_id'],
            ['vehicle_id']
        )
        mapped_data = {data['vehicle_id'][0]: data['vehicle_id_count'] for data in cip_data}
        for vehicle in self:
            vehicle.cip_count = mapped_data.get(vehicle.id, 0)

    def action_view_cip_records(self):
        self.ensure_one()
        return {
            'name': 'CIP Records',
            'type': 'ir.actions.act_window',
            'res_model': 'fleet.cip',
            'view_mode': 'tree,form',
            'domain': [('vehicle_id', '=', self.id)],
            'context': {
                'default_vehicle_id': self.id,
                'search_default_vehicle_id': self.id,
            },
        }
        
    def _update_cip_info(self, cip_record):
        """
        Update vehicle's CIP information after a CIP record is completed
        """
        if cip_record.state == 'completed':
            self.write({
                'last_cip_time': cip_record.cip_datetime,
                'last_cip_id': cip_record.id,
            })
