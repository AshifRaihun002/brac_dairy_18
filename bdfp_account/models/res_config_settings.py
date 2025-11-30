from odoo import models, fields, api, _


class ResCompany(models.Model):
    _inherit = 'res.company'

    current_account_id = fields.Many2one('account.account', string="Current Account", check_company=True)
    cash_requisition_journal_id = fields.Many2one('account.journal', string="Cash Requisition Journal", check_company=True)
    brac_cash_requisition_account_id = fields.Many2one('account.account',
                                                       string="BRAC Cash Requisition Disburse Account",
                                                       check_company=True)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    current_account_id = fields.Many2one('account.account', string="Current Account", check_company=True,
                                            related='company_id.current_account_id', readonly=False)
    cash_requisition_journal_id = fields.Many2one('account.journal', string="Cash Requisition Journal", check_company=True,
                                                  related='company_id.cash_requisition_journal_id', readonly=False)
    brac_cash_requisition_account_id = fields.Many2one('account.account',
                                                       string="BRAC Cash Requisition Disburse Account",
                                                       check_company=True,
                                                       related='company_id.brac_cash_requisition_account_id',
                                                       readonly=False)

    fund_transfer_journal_id = fields.Many2one('account.journal', string="Fund Transfer Journal", check_company=True,
                                               config_parameter='bdfp_account.fund_transfer_journal_id', readonly=False)
