from odoo import models, fields, api, _
from odoo.exceptions import UserError


class LoanInstallment(models.Model):
    _inherit = 'loan.installment'

    farmer_bill_line_id = fields.Many2one('farmer.bill.line',string="Farmer Bill Line")
    farmer_bill_id = fields.Many2one('farmer.bill', string="Farmer Bill")

    def _adjust_single_installment(self, amount_to_adjust):
        self.ensure_one()

        if amount_to_adjust <= 0:
            return

        if amount_to_adjust > self.remaining_amount:
            raise UserError(_("Cannot adjust more than remaining amount!"))

        head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)
        if not head_office:
            raise UserError(_("Head Office not found!"))

        ho_current_account = head_office.current_account_id
        cc_current_account = self.chilling_center_id.current_account_id
        partner_payable = self.partner_id.property_account_payable_id
        external_liability_account = self.loan_management_id.external_liability_account_id

        if not ho_current_account or not cc_current_account:
            raise UserError(_("Current accounts not configured properly!"))

        if self.loan_management_id.loan_type == 'external':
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
                        'credit': amount_to_adjust,
                        'name': f"Adjustment for Installment {self.name}",
                        'loan_management_id': self.loan_management_id.id
                    }),
                    (0, 0, {
                        'account_id': partner_payable.id,
                        'partner_id': self.partner_id.id,
                        'debit': amount_to_adjust,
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
                'journal_id': head_office.loan_journal_id.id,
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
                        'credit': amount_to_adjust,
                        'name': f"Installment Adjustment {self.name}",
                        'loan_management_id': self.loan_management_id.id
                    }),
                    (0, 0, {
                        'account_id': cc_current_account.id,
                        'company_id': head_office.id,
                        'debit': amount_to_adjust,
                        'credit': 0,
                        'name': f"Adjustment for Installment {self.name}",
                        'loan_management_id': self.loan_management_id.id
                    }),
                ]
            })
            ho_move.sudo().action_post()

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
                        'debit': amount_to_adjust,
                        'credit': 0,
                        'company_id': self.chilling_center_id.id,
                        'name': f"Adjustment for Installment {self.name}",
                        'loan_management_id': self.loan_management_id.id
                    }),
                    (0, 0, {
                        'account_id': self.loan_management_id.loan_account_id.id,
                        'company_id': self.chilling_center_id.id,
                        'partner_id': self.partner_id.id,
                        'debit': 0,
                        'credit': amount_to_adjust,
                        'name': f"Adjustment for Installment {self.name}",
                        'loan_management_id': self.loan_management_id.id
                    }),
                ]
            })
            move.sudo().action_post()

        self.adjusted_amount += amount_to_adjust


class ProducerServiceInstallment(models.Model):
    _inherit = 'producer.service.installment'

    farmer_bill_line_id = fields.Many2one('farmer.bill.line', string="Farmer Bill Line")
    farmer_bill_id = fields.Many2one('farmer.bill', string="Farmer Bill")

    def action_adjust(self, amount_to_adjust):
        self.ensure_one()

        if amount_to_adjust <= 0:
            return

        if amount_to_adjust > self.remaining_amount:
            raise UserError(_("Cannot adjust more than the remaining amount!"))

        if not self.chilling_center_id.producer_service_installment_journal_id:
            raise UserError(_("Producer Service Installment Journal not configured for the chilling center!"))

        if not self.partner_id.loan_account_id:
            raise UserError(_("Loan Account is not configured on the farmer!"))

        move = self.env['account.move'].sudo().create({
            'date': self.date,
            'journal_id': self.chilling_center_id.producer_service_installment_journal_id.id,
            'ref': f"Producer Service Installment Adjustment - {self.sale_order_id.name}",
            'company_id': self.chilling_center_id.id,
            'producer_service_installment_id': self.id,
            'farmer_bill_line_adjustment_id': self.farmer_bill_line_id.id,
            'farmer_bill_id': self.farmer_bill_id.id,
            'line_ids': [
                (0, 0, {
                    'account_id': self.partner_id.property_account_payable_id.id,
                    'partner_id': self.partner_id.id,
                    'debit': amount_to_adjust,
                    'credit': 0,
                    'company_id': self.chilling_center_id.id,
                    'name': f"Adjustment for Installment {self.sale_order_id.name}",
                    'producer_service_installment_id': self.id,
                }),
                (0, 0, {
                    'account_id': self.partner_id.loan_account_id.id,
                    'partner_id': self.partner_id.id,
                    'debit': 0,
                    'credit': amount_to_adjust,
                    'company_id': self.chilling_center_id.id,
                    'name': f"Adjustment for Installment {self.sale_order_id.name}",
                    'producer_service_installment_id': self.id,
                }),
            ]
        })
        move.sudo().action_post()

        domain = [
            ('parent_state', '=', 'posted'),
            ('account_type', 'in', ('asset_receivable', 'liability_payable')),
            ('reconciled', '=', False),
        ]

        payment_receivable_lines = self.account_move_id.line_ids.filtered_domain(domain)
        invoice_receivable_lines = move.line_ids.filtered_domain(domain)

        for account in payment_receivable_lines.account_id:
            (payment_receivable_lines + invoice_receivable_lines) \
                .filtered_domain([('account_id', '=', account.id), ('reconciled', '=', False)]) \
                .reconcile()

        self.adjusted_amount += amount_to_adjust


class AccountMove(models.Model):
    _inherit = 'account.move'

    farmer_bill_line_adjustment_id = fields.Many2one('farmer.bill.line', string="Farmer Bill Line Adjustment Reference")
    farmer_bill_id = fields.Many2one('farmer.bill', string="Farmer Bill")
    farmer_bill_line_id = fields.Many2one('farmer.bill.line', string="Farmer Bill Line", help="Inverse field of farmer bill line!")
    additional_addition_deduction_id = fields.Many2one('additional.addition.deduction', string="Additional Addition Deduction")
    is_ai_bill_incentive = fields.Boolean(string="Is AI Bill Incentive?", default=False)

    def action_adjust_producer_service_partial(self, amount_to_adjust):
        self.ensure_one()

        if amount_to_adjust <= 0:
            return

        if amount_to_adjust > self.amount_residual:
            raise UserError(_("Cannot adjust more than the remaining amount!"))

        if not self.company_id.producer_service_journal_id:
            raise UserError(_("Producer Service Journal not configured!"))

        move = self.env['account.move'].sudo().create({
            'date': self.date,
            'journal_id': self.company_id.producer_service_journal_id.id,
            'ref': f"Producer Service Adjustment - {self.sale_order_id.name} - {self.farmer_bill_id.name}",
            'company_id': self.company_id.id,
            'farmer_bill_line_adjustment_id': self.farmer_bill_line_id.id,
            'farmer_bill_id': self.farmer_bill_id.id,
            'adjustment_move_id': self.id,
            'line_ids': [
                (0, 0, {
                    'account_id': self.partner_id.property_account_payable_id.id,
                    'partner_id': self.partner_id.id,
                    'debit': amount_to_adjust,
                    'credit': 0,
                    'company_id': self.company_id.id,
                    'name': f"Producer Service Adjustment {self.sale_order_id.name} - {self.farmer_bill_id.name}",
                }),
                (0, 0, {
                    'account_id': self.partner_id.property_account_receivable_id.id,
                    'partner_id': self.partner_id.id,
                    'debit': 0,
                    'credit': amount_to_adjust,
                    'company_id': self.company_id.id,
                    'name': f"Producer Service Adjustment {self.sale_order_id.name} - {self.farmer_bill_id.name}",
                }),
            ]
        })
        move.sudo().action_post()

        domain = [
            ('parent_state', '=', 'posted'),
            ('account_type', 'in', ('asset_receivable', 'liability_payable')),
            ('reconciled', '=', False),
        ]

        payment_receivable_lines = self.line_ids.filtered_domain(domain)
        invoice_receivable_lines = move.line_ids.filtered_domain(domain)

        for account in payment_receivable_lines.account_id:
            (payment_receivable_lines + invoice_receivable_lines) \
                .filtered_domain([('account_id', '=', account.id), ('reconciled', '=', False)]) \
                .reconcile()


