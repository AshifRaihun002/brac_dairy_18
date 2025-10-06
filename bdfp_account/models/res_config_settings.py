from odoo import models, fields, api, _


class ResCompany(models.Model):
    _inherit = 'res.company'

    current_account_id = fields.Many2one('account.account', string="Current Account", check_company=True)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    current_account_id = fields.Many2one('account.account', string="Current Account", check_company=True,
                                            related='company_id.current_account_id', readonly=False)
