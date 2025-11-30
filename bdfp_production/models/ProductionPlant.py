from odoo import models, fields, api, _
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)


class ProductionPlant(models.Model):
    _name = 'production.plant'
    _order = 'id desc'

    name = fields.Char(string="Plant Name")
    source_location = fields.Many2one('stock.location', string='Source Location')
    destination_location = fields.Many2one('stock.location', string='Destination Location')