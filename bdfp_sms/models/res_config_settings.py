from odoo import fields, models, api


class ResCompany(models.Model):
    _inherit = 'res.company'

    is_sms_active = fields.Boolean(
        string="Activate SMS",
        default=False
    )

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    is_sms_active = fields.Boolean(
        string="Activate SMS",
        related = 'company_id.is_sms_active',
        config_parameter='bdfp_sms.is_sms_active',
        readonly=False
    )
