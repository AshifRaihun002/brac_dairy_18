from odoo import models, fields, api, _


class ResCompany(models.Model):
    _inherit = 'res.company'

    farmer_bill_journal_id = fields.Many2one('account.journal', string="Farmer Bill Journal")
    farmer_bonus_journal_id = fields.Many2one('account.journal', string="Farmer Bonus Service Journal")


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    farmer_bill_journal_id = fields.Many2one('account.journal', related='company_id.farmer_bill_journal_id',
                                             string="Farmer Bill Journal", readonly=False)
    farmer_bonus_journal_id = fields.Many2one('account.journal', related='company_id.farmer_bonus_journal_id',
                                              string="Farmer Bonus Journal", readonly=False)
