from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _prepare_product_base_line_for_taxes_computation(self, product_line):
        """ Convert an account.move.line having display_type='product' into a base line for the taxes computation.

        :param product_line: An account.move.line.
        :return: A base line returned by '_prepare_base_line_for_taxes_computation'.
        """
        self.ensure_one()
        is_invoice = self.is_invoice(include_receipts=True)
        sign = self.direction_sign if is_invoice else 1
        if is_invoice:
            rate = self.invoice_currency_rate
        else:
            rate = (abs(product_line.amount_currency) / abs(product_line.balance)) if product_line.balance else 0.0

        if product_line.vat_and_ait == 'excluding_vat_tax':
            per_unit_tax_amount = product_line.tax_amount / product_line.quantity
            return self.env['account.tax']._prepare_base_line_for_taxes_computation(
                product_line,
                price_unit=product_line.price_unit + per_unit_tax_amount if is_invoice else product_line.amount_currency,
                quantity=product_line.quantity if is_invoice else 1.0,
                discount=product_line.discount if is_invoice else 0.0,
                rate=rate,
                sign=sign,
                special_mode=False if is_invoice else 'total_excluded',
            )
        else:
            return self.env['account.tax']._prepare_base_line_for_taxes_computation(
                product_line,
                price_unit=product_line.price_unit if is_invoice else product_line.amount_currency,
                quantity=product_line.quantity if is_invoice else 1.0,
                discount=product_line.discount if is_invoice else 0.0,
                rate=rate,
                sign=sign,
                special_mode=False if is_invoice else 'total_excluded',
            )

    def button_create_payment(self):
        return {
            'name': _('Vendor Payment'),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'account.payment',
            'target': 'current',
            'context': {
                'default_payment_type': 'outbound',
                'default_partner_type': 'supplier',
                'default_account_move_id': self.id,
                'default_amount': self.amount_residual,
                'default_partner_id': self.partner_id.id,
                'default_date': fields.Date.context_today(self),
                'default_company_id': self.company_id.id
            }
        }