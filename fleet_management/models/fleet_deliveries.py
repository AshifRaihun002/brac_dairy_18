from odoo import models, fields


class FleetTripDeliveries(models.Model):
    _name = 'fleet.trip.deliveries'
    _description = 'Fleet Trip Deliveries'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    trip_id = fields.Many2one('fleet.trip', string='Trip', required=True)
    challan_number = fields.Char(string='Challan Number', required=True)
    chilling_center_id = fields.Many2one('res.company', string='Chilling Center', required=True,
                                         domain=[('is_chilling_center', '=', True)])
    destination_id = fields.Many2one('res.company', string='Destination', required=True,
                                     domain=[('is_factory', '=', True)])
    item_type = fields.Selection([
        ('raw_milk', 'Raw Milk'),
        ('pasteurized_milk', 'Pasteurized Milk'),
        ('other', 'Other'),
    ], string='Item Type', required=True)
    quantity = fields.Float(string='Quantity (Ltr)', required=True)
    value = fields.Float(string='Value')
    fat_percent = fields.Float(string='Fat %')
    snf_percent = fields.Float(string='SNF %')