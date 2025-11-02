from odoo import api, fields, models


class VendorCriteriaRating(models.Model):
    _name = 'vendor.criteria.rating'
    _description = 'Vendor Criteria Rating'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    point = fields.Char(string='Point')
    name = fields.Char(string='Criteria')
    weight = fields.Float(string='Weight(%)')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    type = fields.Selection([
        ('store', 'Store'),
        ('procurement', 'Procurement'),
        ('quality', 'Quality'),
    ], string='Type', copy=False)

