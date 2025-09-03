from odoo import models, fields


class FleetRoute(models.Model):
    _name = 'fleet.route'
    _description = 'Fleet Route'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Route Name', required=True)
    start_location_id = fields.Many2one('res.partner', string='Start Location', required=True)
    end_location_id = fields.Many2one('res.partner', string='End Location', required=True)
    chilling_center_ids = fields.Many2many('res.partner', string='Chilling Centers')
    distance = fields.Float(string='Distance (KM)', required=True)
    estimated_distance = fields.Float(string='Estimated Distance')
    milk_capacity = fields.Float(string='Milk Capacity (Ltrs)')
    estimated_travel_time = fields.Float(string='Estimated Travel Time(Hrs)')
    status = fields.Selection([
        ('active', 'Active'),
        ('inactive', 'Inactive'),
    ], string='Route Status', default='active', readonly=True)