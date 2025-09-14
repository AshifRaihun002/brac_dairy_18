from odoo import models, fields, api, _


class AccountMove(models.Model):
    _inherit = 'account.move'

    loan_management_id = fields.Many2one('loan.management', string='Loan Reference')


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    loan_management_id = fields.Many2one('loan.management', string='Loan Reference')
