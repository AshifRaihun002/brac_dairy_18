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
        domain="[('state', '=', 'disbursed'), ('iou_remaining_amount', '>', 0)]"
    )
    # To show the available amount from the selected IOUs.
    iou_available_amount = fields.Float(
        string="Selected IOU Amount",
        store=True
    )
    iou_settlement_amount = fields.Monetary(
        string="Amount to Settle",
        readonly=True,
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

    @api.constrains('amount', 'iou_available_amount')
    def _validate_amount(self):
        for record in self:
            if record.is_iou_settlement and record.iou_available_amount < record.amount:
                raise ValidationError(
                    _('The amount you are trying to pay is greater than the available amount from the selected IOUs.'))

    @api.onchange('payment_type')
    def _onchange_payment_type(self):
        """Reset fields when changing payment type."""
        if not self.is_iou_settlement:
            self.settled_iou_ids = [(5, 0, 0)]  # Clear the IOUs
            self.iou_settlement_amount = 0
        else:
            # When switching to IOU settlement, reset the settlement amount.
            self.iou_settlement_amount = 0

    def _create_payment_vals_from_wizard(self):
        """
        Override to handle the 'iou_settlement' case.
        """
        if self.is_iou_settlement:
            # Pass the value from our new field.
            return {
                'iou_settlement': True,
                'settled_iou_ids': self.settled_iou_ids,
                'amount': self.iou_settlement_amount
            }
        return super()._create_payment_vals_from_wizard()

    def _create_account_move(self,debit_account,credit_account,amount,partner_id):

        pass


    def _create_reconciliation_move(self, expense_sheet, amount):
        """Create the journal entry to clear the payable and IOU advance accounts."""
        payable_line = expense_sheet.account_move_id.line_ids.filtered(
            lambda l: l.account_id.account_type == 'liability_payable' and l.credit > 0
        )
        if not payable_line:
            raise UserError(_("Could not find the payable line for this expense sheet."))

        iou_account = self.settled_iou_ids[0].iou_account_id
        if not iou_account:
            raise UserError(_("The IOU does not have an Advance Account set."))

        move = self.env['account.move'].create({
            'ref': f'IOU Settlement for {expense_sheet.name}',
            'journal_id': iou_account.company_id.account_journal_id.id,
            'line_ids': [
                (0, 0, {
                    'name': _('IOU Settlement'),
                    'account_id': payable_line[0].account_id.id,
                    'debit': amount,
                    'credit': 0,
                    'partner_id': expense_sheet.employee_id.address_home_id.id,
                }),
                (0, 0, {
                    'name': _('IOU Settlement'),
                    'account_id': iou_account.id,
                    'debit': 0,
                    'credit': amount,
                    'partner_id': expense_sheet.employee_id.address_home_id.id,
                }),
            ]
        })
        move.action_post()

        (payable_line[0] + move.line_ids.filtered(lambda l: l.account_id == payable_line[0].account_id)).reconcile()

    def _create_iou_adjustments(self, expense_sheet, ious, total_settle_amount):
        """
        Creates iou.adjustment records and the corresponding journal entry
        to reconcile the accounts.
        """
        remaining_settle_amount = total_settle_amount

        for iou in ious:
            if remaining_settle_amount <= 0:
                break

            amount_to_use = min(iou.iou_remaining_amount, remaining_settle_amount)

            self.env['iou.adjustment'].create({
                'iou_request_id': iou.id,
                'expense_sheet_id': expense_sheet.id,
                'amount': amount_to_use,
                'reason': f"Settled via expense report {expense_sheet.name}"
            })
            remaining_settle_amount -= amount_to_use

        self._create_reconciliation_move(expense_sheet, total_settle_amount)

    def action_create_payments(self):
        """
        Override the main action. If it's an IOU settlement, we create
        IOU Adjustments. Otherwise, we call the original method.
        """
        payment_vals = self._create_payment_vals_from_wizard()

        if payment_vals.get('iou_settlement'):
            if payment_vals['amount'] <= 0:
                raise UserError(_("Amount to settle must be greater than zero."))

            # expense_sheet = self.env['hr.expense.sheet'].browse(self.env.context.get('active_ids'))
            if not self.line_ids:
                raise UserError(_("Atleast one line is required."))
            expense_sheet = self.line_ids[0].move_id.expense_sheet_id
            # if not expense_sheet or len(expense_sheet) > 1:
            #     raise UserError(_("IOU settlement must be done from a single expense sheet."))

            self._create_iou_adjustments(expense_sheet, payment_vals['settled_iou_ids'], payment_vals['amount'])
            return {'type': 'ir.actions.act_window_close'}

        return super(AccountPaymentRegister, self).action_create_payments()
