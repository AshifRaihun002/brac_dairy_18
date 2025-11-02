from odoo import models, fields, api, _


class ResCompany(models.Model):
    _inherit = 'res.company'

    minimum_cattle = fields.Integer(string="Minimum Cattle", default=0)
    minimum_number_of_milk_collections = fields.Integer(string="Minimum Number of Milk Collections (Days)", default=0)
    installment_multiplier = fields.Float(string="Installment Multiplier", default=0)
    loan_account_id = fields.Many2one('account.account', string="Loan Account", check_company=True)
    loan_journal_id = fields.Many2one('account.journal', string="Loan Journal", check_company=True)
    interest_journal_id = fields.Many2one('account.journal', string="Interest Journal", check_company=True)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    minimum_cattle = fields.Integer(string="Minimum Cattle", related='company_id.minimum_cattle', readonly=False)
    minimum_number_of_milk_collections = fields.Integer(string="Minimum Number of Milk Collections (Days)", related='company_id.minimum_number_of_milk_collections', readonly=False)
    installment_multiplier = fields.Float(string="Installment Multiplier", related='company_id.installment_multiplier', readonly=False)
    loan_account_id = fields.Many2one('account.account', string="Loan Account", related='company_id.loan_account_id', readonly=False, check_company=True)
    loan_journal_id = fields.Many2one('account.journal', string="Loan Journal", related='company_id.loan_journal_id', readonly=False, check_company=True)
    interest_journal_id = fields.Many2one('account.journal', string="Interest Journal", related='company_id.interest_journal_id', readonly=False, check_company=True)