from odoo import models, fields


class ResCompany(models.Model):
    _inherit = 'res.company'

    is_direct_purchase_line_limit_active = fields.Boolean(
        string="Activate Direct Purchase Line Limit",
        default=False,
        help="Enable validation based on each direct purchase line amount."
    )
    direct_purchase_line_limit = fields.Float(
        string="Direct Purchase Line Limit",
        help="Maximum allowed amount per direct purchase line without additional approval."
    )


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    is_direct_purchase_line_limit_active = fields.Boolean(
        related='company_id.is_direct_purchase_line_limit_active',
        string="Activate Direct Purchase Line Limit",
        readonly=False
    )
    direct_purchase_line_limit = fields.Float(
        related='company_id.direct_purchase_line_limit',
        string="Direct Purchase Line Limit",
        readonly=False
    )