from odoo import models, fields, api, _
from odoo.exceptions import UserError


class LoanInstallmentCashRecoveryWizard(models.TransientModel):
    _name = 'loan.installment.cash.recovery.wizard'
    _description = 'Loan Installment Cash Recovery Wizard'

    installment_id = fields.Many2one('loan.installment', string="Installment", required=True, readonly=True)
    date = fields.Date(string="Date", default=fields.Date.context_today, required=True)
    journal_id = fields.Many2one('account.journal', string="Journal", domain="[('type', 'in', ('bank', 'cash')), ('company_id', '=', chilling_center_id)]",
                                 required=True)
    account_id = fields.Many2one('account.account', string="Account", domain="[('company_ids', '=', chilling_center_id)]")
    amount = fields.Float(string="Amount", required=True)
    remarks = fields.Text(string="Remarks")
    chilling_center_id = fields.Many2one('res.company', string='Chilling Center',
                                         related='installment_id.chilling_center_id')

    def action_confirm(self):
        self.ensure_one()
        installment = self.installment_id
        loan = installment.loan_management_id

        head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)
        if not head_office:
            raise UserError(_("Head Office not found!"))

        ho_current_account = head_office.current_account_id
        cc_current_account = self.chilling_center_id.current_account_id
        ho_loan_journal = head_office.loan_journal_id
        if not ho_current_account or not cc_current_account or not ho_loan_journal:
            raise UserError(_("Head Office or Chilling Center Current Account or HO Loan Journal not found!"))

        external_liability_account = loan.external_liability_account_id
        if not external_liability_account and loan.loan_type == 'external':
            raise UserError(_("External Liability Account not found!"))


        if self.amount <= 0:
            raise UserError(_("Payment amount must be greater than 0!"))

        if self.amount > self.installment_id.remaining_amount:
            raise UserError(_("Payment amount cannot be greater than remaining amount!"))

        if loan.loan_type == 'external':
            cc_move = self.env['account.move'].sudo().create({
                'date': self.date,
                'journal_id': self.journal_id.id,
                'ref': f"Installment Cash Recovery for CC - {loan.name} - {installment.name}",
                'company_id': self.chilling_center_id.id,
                'loan_installment_cash_recovery_id': installment.id,
                'loan_management_id': loan.id,
                'is_cash_recovery': True,
                'line_ids': [
                    (0, 0, {
                        'account_id': ho_current_account.id,
                        'company_id': self.chilling_center_id.id,
                        'partner_id': loan.partner_id.id,
                        'debit': 0,
                        'credit': self.amount,
                        'name': self.remarks or f"Cash Recovery for Installment {installment.name}",
                        'loan_management_id': loan.id
                    }),
                    (0, 0, {
                        'account_id': self.journal_id.default_account_id.id,
                        'partner_id': loan.partner_id.id,
                        'debit': self.amount,
                        'company_id': self.chilling_center_id.id,
                        'credit': 0,
                        'name': self.remarks or f"Cash Recovery for Installment {installment.name}",
                        'loan_management_id': loan.id
                    }),
                ]
            })
            cc_move.sudo().action_post()

            ho_move = self.env['account.move'].sudo().create({
                'date': self.date,
                'journal_id': ho_loan_journal.id,
                'ref': f"Installment Cash Recovery for HO - {loan.name} - {installment.name}",
                'company_id': head_office.id,
                'loan_installment_cash_recovery_id': installment.id,
                'loan_management_id': loan.id,
                'is_cash_recovery': True,
                'line_ids': [
                    (0, 0, {
                        'account_id': external_liability_account.id,
                        'company_id': head_office.id,
                        'debit': 0,
                        'credit': self.amount,
                        'name': self.remarks or f"Cash Recovery for Installment {installment.name}",
                        'loan_management_id': loan.id
                    }),
                    (0, 0, {
                        'account_id': cc_current_account.id,
                        'debit': self.amount,
                        'company_id': head_office.id,
                        'credit': 0,
                        'name': self.remarks or f"Cash Recovery for Installment {installment.name}",
                        'loan_management_id': loan.id
                    }),
                ]
            })
            ho_move.sudo().action_post()

            installment.adjusted_amount += self.amount
            loan.total_cash_recovery_amount += self.amount

        else:
            move = self.env['account.move'].sudo().create({
                'date': self.date,
                'journal_id': self.journal_id.id,
                'ref': f"Installment Cash Recovery (Internal Loan) - {loan.name} - {installment.name}",
                'company_id': self.chilling_center_id.id,
                'loan_installment_cash_recovery_id': installment.id,
                'loan_management_id': loan.id,
                'is_cash_recovery': True,
                'line_ids': [
                    (0, 0, {
                        'account_id': self.account_id.id,
                        'partner_id': loan.partner_id.id,
                        'debit': 0,
                        'credit': self.amount,
                        'company_id': self.chilling_center_id.id,
                        'name': self.remarks or f"Cash Recovery for Installment {installment.name}",
                        'loan_management_id': loan.id
                    }),
                    (0, 0, {
                        'account_id': self.journal_id.default_account_id.id,
                        'partner_id': loan.partner_id.id,
                        'debit': self.amount,
                        'credit': 0,
                        'company_id': self.chilling_center_id.id,
                        'name': self.remarks or f"Cash Recovery for Installment {installment.name}",
                        'loan_management_id': loan.id
                    }),
                ]
            })
            move.sudo().action_post()

            installment.adjusted_amount += self.amount
            loan.total_cash_recovery_amount += self.amount

