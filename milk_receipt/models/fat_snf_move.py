from odoo import models, fields, api, _



class FatSnfMove(models.Model):
    _name = 'fat.snf.move'
    _description = 'Fat SNF Move'
    _order = 'id desc'

    name = fields.Char(string='Name', required=True, copy=False, readonly=True,
                       default=lambda self: _('New'))
    qty_kg = fields.Float(string='Quantity (Kgs)')
    fat_kg = fields.Float(string='Fat (Kgs)')
    snf_kg = fields.Float(string='SNF (Kgs)')
    date_time = fields.Datetime(string='Date Time', default=fields.Datetime.now)
    source_location_id = fields.Many2one('stock.location', string='Source Location')
    destination_location_id = fields.Many2one('stock.location', string='Destination Location')
