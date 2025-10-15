from odoo import models, fields, api, _
from odoo.exceptions import UserError,ValidationError

class DirectPurchaseConfig(models.Model):
    _name = 'direct.purchase.config'
    _description = 'Direct Purchase Configuration'

    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    direct_purchase_limit = fields.Float(
        string='Direct Purchase Limit',
        default=50000.0,
        help="Maximum allowed amount for direct purchases without additional approval"
    )
    is_active = fields.Boolean(string='Active', default=True)
    concern_dept = fields.Many2one('hr.department', string='Concern Department', readonly=False,
                                   domain="[('is_procurement', '=', True)]")

    _sql_constraints = [
        ('limit_positive', 'CHECK(direct_purchase_limit >= 0)',
         'Direct purchase limit must be positive!'),
    ]

    @api.model
    def get_direct_purchase_limit(self):
        """Get the direct purchase limit for current company"""
        config = self.search([
            ('company_id', '=', self.env.company.id),
            ('is_active', '=', True)
        ], limit=1)
        # Return the limit if config exists, otherwise return False
        return config.direct_purchase_limit if config else False

