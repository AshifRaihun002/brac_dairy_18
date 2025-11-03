from odoo import models, fields, api, _


class AccountMove(models.Model):
    _inherit = 'account.move'

    loan_management_id = fields.Many2one('loan.management', string='Loan Reference')
    loan_installment_cash_recovery_id = fields.Many2one('loan.installment', string='Loan Installment Cash Recovery')
    is_cash_recovery = fields.Boolean(string='Is Cash Recovery', default=False)
    loan_installment_adjustment_id = fields.Many2one('loan.installment', string='Loan Installment')
    staff_loan_id = fields.Many2one('staff.loan', string='Staff Loan')
    staff_loan_installment_id = fields.Many2one('staff.loan.installment.line', string='Staff Loan Installment')
    loan_modification_id = fields.Many2one('loan.modification', string='Loan Modification')


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    loan_management_id = fields.Many2one('loan.management', string='Loan Reference')
    staff_loan_id = fields.Many2one('staff.loan', string='Staff Loan')
    staff_loan_installment_id = fields.Many2one('staff.loan.installment.line', string='Staff Loan Installment')
    loan_modification_id = fields.Many2one('loan.modification', string='Loan Modification')
