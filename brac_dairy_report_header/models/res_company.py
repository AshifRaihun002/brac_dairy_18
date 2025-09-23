from odoo import models, fields


class CompanyExtend(models.Model):
    _inherit = 'res.company'

    factory_address = fields.Many2one('res.partner', string="Factory Address")