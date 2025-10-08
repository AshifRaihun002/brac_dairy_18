from odoo import models, fields, _

class Department(models.Model):
    _inherit = "hr.department"   # Inherit the existing model

    is_procurement = fields.Boolean(
        string="Is Procurement Department",
        help="Check this if the department is related to procurement."
    )
    location_id = fields.Many2one(
        'stock.location', string="Location",
        domain="[('usage', '=', 'internal'), '|', ('company_id', '=', False), ('company_id', '=', company_id)]"
    )