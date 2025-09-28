from odoo import models, fields, api, _
from odoo.exceptions import UserError


class LoanInstallment(models.Model):
    _inherit = 'loan.installment'

    farmer_bill_line_id = fields.Many2one('farmer.bill.line',string="Farmer Bill Line")
    farmer_bill_id = fields.Many2one('farmer.bill', string="Farmer Bill")


    def _adjust_single_installment(self):
        self.ensure_one()
        head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)
        ho_current_account = head_office.current_account_id

        if not head_office or not ho_current_account:
            raise UserError(_("Head Office or Current Account not found!"))

        partner_payable = self.partner_id.property_account_payable_id
        cc_current_account = self.chilling_center_id.current_account_id
        external_liability_account = self.loan_management_id.external_liability_account_id

        if self.loan_management_id.loan_type == 'external':
            if not partner_payable or not cc_current_account:
                raise UserError(_("Payable Account or Current Account not found!"))

            cc_move = self.env['account.move'].sudo().create({
                'date': self.date,
                'journal_id': self.loan_management_id.receiving_bank_journal_id.id,
                'ref': f"Installment Adjustment for CC - {self.loan_management_id.name} - {self.name}",
                'company_id': self.chilling_center_id.id,
                'loan_installment_adjustment_id': self.id,
                'loan_management_id': self.loan_management_id.id,
                'farmer_bill_id': self.farmer_bill_id.id,
                'farmer_bill_line_adjustment_id': self.farmer_bill_line_id.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': ho_current_account.id,
                        'company_id': self.chilling_center_id.id,
                        'debit': 0,
                        'credit': self.amount,
                        'name': f"Adjustment for Installment {self.name}",
                        'loan_management_id': self.loan_management_id.id
                    }),
                    (0, 0, {
                        'account_id': partner_payable.id,
                        'partner_id': self.partner_id.id,
                        'debit': self.amount,
                        'company_id': self.chilling_center_id.id,
                        'credit': 0,
                        'name': f"Adjustment for Installment {self.name}",
                        'loan_management_id': self.loan_management_id.id
                    }),
                ]
            })
            cc_move.sudo().action_post()

            ho_move = self.env['account.move'].sudo().create({
                'date': self.date,
                'journal_id': self.loan_management_id.receiving_bank_journal_id.id,
                'ref': f"Installment Adjustment for HO - {self.loan_management_id.name} - {self.name}",
                'company_id': head_office.id,
                'loan_installment_adjustment_id': self.id,
                'loan_management_id': self.loan_management_id.id,
                'farmer_bill_id': self.farmer_bill_id.id,
                'farmer_bill_line_adjustment_id': self.farmer_bill_line_id.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': external_liability_account.id,
                        'company_id': head_office.id,
                        'debit': 0,
                        'credit': self.amount,
                        'name': f"Adjustment for Installment {self.name}",
                        'loan_management_id': self.loan_management_id.id
                    }),
                    (0, 0, {
                        'account_id': cc_current_account.id,
                        'debit': self.amount,
                        'company_id': head_office.id,
                        'credit': 0,
                        'name': f"Adjustment for Installment {self.name}",
                        'loan_management_id': self.loan_management_id.id
                    }),
                ]
            })
            ho_move.sudo().action_post()

            self.sudo().write({
                'status': 'adjusted',
                'cc_adjustment_move_id': cc_move.id,
                'ho_adjustment_move_id': ho_move.id
            })

        else:
            milk = self.env['product.product'].sudo().search([('is_milk', '=', True)], limit=1)
            if not milk:
                raise UserError(_("Milk Product not found!"))
            expense_account = milk.property_account_expense_id.id or milk.categ_id.property_account_expense_categ_id.id
            if not expense_account:
                raise UserError(_("Expense Account not found!"))

            move = self.env['account.move'].sudo().create({
                'date': self.date,
                'journal_id': self.loan_management_id.receiving_bank_journal_id.id,
                'ref': f"Installment Adjustment (Internal) - {self.loan_management_id.name} - {self.name}",
                'company_id': self.chilling_center_id.id,
                'loan_installment_adjustment_id': self.id,
                'loan_management_id': self.loan_management_id.id,
                'farmer_bill_id': self.farmer_bill_id.id,
                'farmer_bill_line_adjustment_id': self.farmer_bill_line_id.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': expense_account,
                        'partner_id': self.partner_id.id,
                        'debit': self.amount,
                        'credit': 0,
                        'company_id': self.chilling_center_id.id,
                        'name': f"Adjustment for Installment {self.name}",
                        'loan_management_id': self.loan_management_id.id
                    }),
                    (0, 0, {
                        'account_id': self.loan_management_id.loan_account_id.id,
                        'debit': 0,
                        'partner_id': self.partner_id.id,
                        'credit': self.amount,
                        'company_id': self.chilling_center_id.id,
                        'name': f"Adjustment for Installment {self.name}",
                        'loan_management_id': self.loan_management_id.id
                    }),
                ]
            })
            move.sudo().action_post()

            self.sudo().write({
                'status': 'adjusted',
                'cc_adjustment_move_id': move.id
            })


class ProducerServiceInstallment(models.Model):
    _inherit = 'producer.service.installment'

    farmer_bill_line_id = fields.Many2one('farmer.bill.line', string="Farmer Bill Line")
    farmer_bill_id = fields.Many2one('farmer.bill', string="Farmer Bill")

    def action_adjust(self):
        self.ensure_one()

        if self.status == 'not_adjusted':
            if not self.company_id.producer_service_installment_journal_id:
                raise UserError(_("Producer Service Installment Journal not found!"))

            if not self.partner_id.loan_account_id:
                raise UserError(_("Loan Account not found!"))

            move = self.env['account.move'].sudo().create({
                'date': self.date,
                'journal_id': self.company_id.producer_service_installment_journal_id,
                'ref': f"Producer Service Installment Adjustment - {self.sale_order_id.name}",
                'company_id': self.chilling_center_id.id,
                'producer_service_installment_id': self.id,
                'farmer_bill_line_adjustment_id': self.farmer_bill_line_id.id,
                'farmer_bill_id': self.farmer_bill_id.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': self.partner_id.property_account_payable_id.id,
                        'partner_id': self.partner_id.id,
                        'debit': self.amount,
                        'credit': 0,
                        'company_id': self.chilling_center_id.id,
                        'name': f"Adjustment for Installment {self.sale_order_id.name}",
                        'producer_service_installment_id': self.id
                    }),
                    (0, 0, {
                        'account_id': self.partner_id.loan_account_id.id,
                        'debit': 0,
                        'partner_id': self.partner_id.id,
                        'credit': self.amount,
                        'company_id': self.chilling_center_id.id,
                        'name': f"Adjustment for Installment {self.sale_order_id.name}",
                        'producer_service_installment_id': self.id
                    }),
                ]
            })
            move.sudo().action_post()

            self.status = 'adjusted'
            self.adjustment_move_id = move.id


class AccountMove(models.Model):
    _inherit = 'account.move'

    farmer_bill_line_adjustment_id = fields.Many2one('farmer.bill.line', string="Farmer Bill Line Adjustment Reference")
    farmer_bill_id = fields.Many2one('farmer.bill', string="Farmer Bill")
    farmer_bill_line_id = fields.Many2one('farmer.bill.line', string="Farmer Bill Line", help="Inverse field of farmer bill line!")
    additional_addition_deduction_id = fields.Many2one('additional.addition.deduction', string="Additional Addition Deduction")

    def action_adjust_producer_service(self):
        self.ensure_one()

        if not self.is_adjusted_with_bill and self.is_producer_service and self.producer_service_type == 'cash':
            if not self.company_id.producer_service_journal_id:
                raise UserError(_("Producer Service Journal not found!"))

            move = self.env['account.move'].sudo().create({
                'date': self.date,
                'journal_id': self.company_id.producer_service_journal_id.id,
                'ref': f"Producer Service Adjustment - {self.sale_order_id.name} - {self.farmer_bill_id.name}",
                'company_id': self.chilling_center_id.id,
                'farmer_bill_line_adjustment_id': self.farmer_bill_line_id.id,
                'farmer_bill_id': self.farmer_bill_id.id,
                'adjustment_move_id': self.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': self.partner_id.property_account_payable_id.id,
                        'partner_id': self.partner_id.id,
                        'debit': self.amount,
                        'credit': 0,
                        'company_id': self.chilling_center_id.id,
                        'name': f"Producer Service Adjustment {self.sale_order_id.name} - {self.farmer_bill_id.name}",
                    }),
                    (0, 0, {
                        'account_id': self.partner_id.property_account_receivable_id.id.id,
                        'debit': 0,
                        'partner_id': self.partner_id.id,
                        'credit': self.amount,
                        'company_id': self.chilling_center_id.id,
                        'name': f"Producer Service Adjustment {self.sale_order_id.name} - {self.farmer_bill_id.name}",
                    }),
                ]
            })
            move.sudo().action_post()

            self.is_adjusted_with_bill = True
