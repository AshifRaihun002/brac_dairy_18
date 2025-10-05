# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class AccountPaymentRegister(models.TransientModel):
    """
    Inherit the payment wizard to add the IOU settlement functionality.
    """
    _inherit = 'account.payment.register'

    # --- New Fields for IOU Settlement ---
    # payment_type = fields.Selection(
    #     [('regular', 'Regular Payment'), ('iou_settlement', 'Settle with IOU')],
    #     string="Payment Type",
    #     default='regular',
    #     readonly=False,
    #
    # )
    employee_id = fields.Many2one('hr.employee', string="Employee")
    is_iou_settlement = fields.Boolean(
        string="Is IOU Settlement",
        default=False,
    )
    # This field will hold the IOUs that the user selects.
    settled_iou_ids = fields.Many2many(
        'iou.request',
        'account_payment_register_iou_rel',
        'wizard_id', 'iou_id',
        string="IOUs to Settle",
        domain="[('state', '=', 'disbursed'),('employee_id','=',employee_id),('iou_remaining_amount','>',0)]"
    )
    # To show the available amount from the selected IOUs.
    iou_available_amount = fields.Float(
        string="Selected IOU Amount",
        store=True
    )
    iou_settlement_amount = fields.Monetary(
        string="Amount to Settle",
        help="The amount that will be settled using the selected IOUs.",
        store=True
    )

    @api.onchange('settled_iou_ids')
    def _compute_iou_available_amount(self):
        for record in self:
            record.iou_available_amount = sum(record.settled_iou_ids.mapped('iou_remaining_amount'))

    @api.onchange('settled_iou_ids')
    def _onchange_settled_iou_ids(self):
        """When IOUs are selected, update the NEW settlement amount field."""
        if self.is_iou_settlement:
            amount_to_settle = min(self.iou_available_amount, self.source_amount)
            # Update the new field instead of the original 'amount' field.
            self.iou_settlement_amount = amount_to_settle

    # @api.constrains('amount', 'iou_available_amount')
    # def _validate_amount(self):
    #     for record in self:
    #         if record.is_iou_settlement and record.iou_available_amount < record.amount:
    #             raise ValidationError(
    #                 _('The amount you are trying to pay is greater than the available amount from the selected IOUs.'))

    @api.onchange('payment_type')
    def _onchange_payment_type(self):
        """Reset fields when changing payment type."""
        if not self.is_iou_settlement:
            self.settled_iou_ids = [(5, 0, 0)]  # Clear the IOUs
            self.iou_settlement_amount = 0
        else:
            # When switching to IOU settlement, reset the settlement amount.
            self.iou_settlement_amount = 0

    def _create_iou_adjustment_vals(self,expense_sheet, iou_id, amount, reason):
        return {
            'iou_request_id': iou_id.id,
            'expense_sheet_id': expense_sheet.id,
            'adjustment_date': expense_sheet.adjustment_date,
            'amount': amount,
            'reason': reason,
        }

    def _create_iou_adjustments(self, expense_sheet, ious, total_settle_amount):
        """
        Creates iou.adjustment records and the corresponding journal entry
        to reconcile the accounts.
        """
        iou_journal = expense_sheet.payment_method_line_id.journal_id
        iou_account = expense_sheet.employee_id.iou_account_id
        if not iou_journal or not iou_account:
            raise UserError(_(
                "Please configure the IOU Settlement Journal and IOU Clearing Account in the Accounting settings."
            ))

        # payable_account_id = expense_sheet._get_expense_account_destination()
        validate_account_id = self.payment_method_line_id.payment_account_id
        if not validate_account_id:
            raise UserError(_(
                "Please configure the Expense Journal and Outstanding Payment Account in the Journals."
            ))
        payable_account_id = self.journal_id.default_account_id

        move_vals = {
            'ref': _(f'IOU Settlement for: {expense_sheet.name}-{expense_sheet.id}'),
            'journal_id': iou_journal.id,
            'date': expense_sheet.accounting_date or fields.Date.today(),
            'iou_expense_id': expense_sheet.id,  # Link back to the sheet
            'company_id': expense_sheet.company_id.id,
            'is_iou_settlement_move': True,
            'line_ids': [
                # Debit the payable account to reduce the amount owed to the employee.
                (0, 0, {
                    'name': _('IOU Settlement : %s') % expense_sheet.employee_id.name,
                    'account_id': payable_account_id.id,
                    'debit': total_settle_amount,
                    'credit': 0.0,
                    'partner_id': expense_sheet.employee_id.address_id.id,
                    'company_id': expense_sheet.company_id.id,
                }),
                # Credit the IOU clearing account.
                (0, 0, {
                    'name': _('IOU Settlement: %s') % expense_sheet.employee_id.name,
                    'account_id': iou_account.id,
                    'debit': 0.0,
                    'credit': total_settle_amount,
                    'partner_id': expense_sheet.employee_id.address_id.id,
                    'company_id': expense_sheet.company_id.id,
                }),
            ]
        }

        iou_move = self.env['account.move'].sudo().create(move_vals)
        iou_move.action_post()
        expense_sheet.iou_account_move_id = iou_move.id
        amount_to_settle_iou =total_settle_amount
        for iou in ious:
            if amount_to_settle_iou >= iou.iou_remaining_amount:
                if amount_to_settle_iou != 0:
                    iou_adjustment_vals = self._create_iou_adjustment_vals(expense_sheet,iou, iou.iou_remaining_amount,
                                                                           f'Settling expense {expense_sheet.name}')
                    amount_to_settle_iou -= iou.iou_remaining_amount
                    self.env['iou.adjustment'].sudo().create(iou_adjustment_vals)
                    iou.write({'state': 'settled'})
            elif amount_to_settle_iou < iou.iou_remaining_amount:
                if amount_to_settle_iou != 0:
                    iou_adjustment_vals = self._create_iou_adjustment_vals(expense_sheet,iou, amount_to_settle_iou,
                                                                       f'Settling expense {expense_sheet.name}')
                    self.env['iou.adjustment'].sudo().create(iou_adjustment_vals)
                    amount_to_settle_iou = 0
            else:
                raise UserError(_("Amount to settle IOU is greater than IOU remaining amount"))

    def action_create_payments(self):
        """
        Override the main action. If it's an IOU settlement, we create
        IOU Adjustments. Otherwise, we call the original method.
        """
        payment_vals = self._create_payment_vals_from_wizard(self.batches)
        if self.is_iou_settlement:
            if self.iou_settlement_amount <= 0:
                raise UserError(_("Amount to settle must be greater than zero."))

            # expense_sheet = self.env['hr.expense.sheet'].browse(self.env.context.get('active_ids'))
            if not self.line_ids:
                raise UserError(_("Atleast one line is required."))
            expense_sheet = self.line_ids[0].move_id.expense_sheet_id
            # if not expense_sheet or len(expense_sheet) > 1:
            #     raise UserError(_("IOU settlement must be done from a single expense sheet."))

            self._create_iou_adjustments(expense_sheet, self.settled_iou_ids, self.iou_settlement_amount)
            # return {'type': 'ir.actions.act_window_close'}

        return super(AccountPaymentRegister, self).action_create_payments()
