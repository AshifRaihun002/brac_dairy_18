from odoo import api, fields, models, _


class GeneratorConfiguration(models.Model):
    _name = 'generator.configuration'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Generator Configuration'

    name = fields.Char(string="Name", required=True, tracking=True)
    per_hour_consumption = fields.Float(string="Per Hour Consumption Quantity", required=True, tracking=True)

