from odoo import api, models, fields, _


class ResPartner(models.Model):
    _inherit = "res.partner"

    is_farmer = fields.Boolean(string="Is Farmer", default=False)
    is_society_manager = fields.Boolean(string="Is Society Manager", default=False)
    is_model_farmer = fields.Boolean(string="Is Model Farmer", default=False)
    active_status = fields.Selection([
        ('active', 'Active'),
        ('inactive', 'Inactive')
    ], string="Active Status", tracking=True)

