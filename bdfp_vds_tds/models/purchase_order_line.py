from odoo import models, fields, api, _
from odoo.tools.float_utils import float_is_zero, float_repr, float_round, float_compare


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    vat_and_ait = fields.Selection([('including_vat_tax', 'Including VAT and Tax'),
                                    ('excluding_vat_tax', 'Excluding VAT and Tax'),
                                    ('vat_exclude_tax_include', 'VAT Exclude Tax Included'),
                                    ('vat_exempted_tax_include', 'VAT Exempted Tax Included'),
                                    ('vat_include_tax_exempted', 'VAT Included Tax Exempted')],
                                   default='including_vat_tax', string='VAT & AIT')

    vds_category_id = fields.Many2one('vds.tds.category', string='VDS Category')
    tds_category_id = fields.Many2one('vds.tds.category', string='TDS Category')
    tax_rate = fields.Float('Tax Rate', digits=(16, 2))
    tax_amount = fields.Float('Tax Amount', digits=(16, 2), compute='_compute_tax_amount', store=True)
    rebate_applicable = fields.Boolean(string='Rebate Applicable', default=False)

    @api.onchange('product_id')
    def _onchange_product_set_rebate(self):
        if self.product_id:
            self.rebate_applicable = self.product_id.product_tmpl_id.rebate_applicable
        else:
            self.rebate_applicable = False

    def _prepare_account_move_line(self, move=False):
        result = super()._prepare_account_move_line(move=move)

        result.update({
            'vat_and_ait': self.vat_and_ait,
            'vds_category_id': self.vds_category_id.id or False,
            'tds_category_id': self.tds_category_id.id or False,
            'tax_rate': self.tax_rate or 0.0,
            'tax_amount': self.tax_amount or 0.0,
            'rebate_applicable': self.rebate_applicable
        })
        return result

    @api.depends('tax_rate', 'tds_category_id', 'price_subtotal', 'vat_and_ait', 'taxes_id')
    def _compute_tax_amount(self):
        for line in self:
            if line.vat_and_ait == 'including_vat_tax':
                accum_base = line.price_subtotal
                line.tax_amount = accum_base * (line.tax_rate / 100.0)

            elif line.vat_and_ait == 'vat_exempted_tax_include':
                accum_base = line.price_subtotal
                line.tax_amount = accum_base * (line.tax_rate / 100.0)

            elif line.vat_and_ait == 'vat_include_tax_exempted':
                line.tax_amount = 0.0

            elif line.vat_and_ait == 'vat_exclude_tax_include':
                accum_base = line.price_subtotal
                line.tax_amount = accum_base * (line.tax_rate / 100.0)

            elif line.vat_and_ait == 'excluding_vat_tax':
                line_amount = line.product_qty * line.price_unit
                divisor = (100 - line.tax_rate) if line.tax_rate else 1
                base = (line_amount * 100) / divisor if line_amount else 0.0
                accum_base = base
                line.tax_amount = accum_base * (line.tax_rate / 100.0)

            else:
                line.tax_amount = 0


    @api.depends('product_qty', 'price_unit', 'taxes_id', 'discount', 'tax_amount', 'vat_and_ait')
    def _compute_amount(self):
        for line in self:
            base_line = line._prepare_base_line_for_taxes_computation()
            self.env['account.tax']._add_tax_details_in_base_line(base_line, line.company_id)

            # line.price_subtotal = base_line['tax_details']['raw_total_excluded_currency']

            if line.vat_and_ait == 'excluding_vat_tax':
                line.price_subtotal = base_line['tax_details']['raw_total_excluded_currency'] - line.tax_amount
                line.price_total = base_line['tax_details']['raw_total_included_currency']
                line.price_tax = line.price_total - line.price_subtotal - line.tax_amount
            else:
                line.price_total = base_line['tax_details']['raw_total_included_currency']
                line.price_subtotal = base_line['tax_details']['raw_total_excluded_currency']
                line.price_tax = line.price_total - line.price_subtotal


    def _prepare_base_line_for_taxes_computation(self):
        """ Convert the current record to a dictionary in order to use the generic taxes computation method
        defined on account.tax.

        :return: A python dictionary.
        """
        self.ensure_one()
        if self.vat_and_ait == 'excluding_vat_tax':
            per_unit_tax_amount = self.tax_amount / self.product_qty
            return self.env['account.tax']._prepare_base_line_for_taxes_computation(
                self,
                tax_ids=self.taxes_id,
                quantity=self.product_qty,
                price_unit = self.price_unit + per_unit_tax_amount,
                partner_id=self.order_id.partner_id,
                currency_id=self.order_id.currency_id or self.order_id.company_id.currency_id,
                rate=self.order_id.currency_rate,
            )
        else:
            return self.env['account.tax']._prepare_base_line_for_taxes_computation(
                self,
                tax_ids=self.taxes_id,
                quantity=self.product_qty,
                partner_id=self.order_id.partner_id,
                currency_id=self.order_id.currency_id or self.order_id.company_id.currency_id,
                rate=self.order_id.currency_rate,
            )

    @api.onchange('tds_category_id')
    def _onchange_tds_requires_vds(self):
        if self.tds_category_id and not self.vds_category_id:
            self.tds_category_id = False
            return {
                'warning': {
                    'title': _("VDS Required"),
                    'message': _("You must select a VDS category before choosing a TDS category!"),
                }
            }

    @api.onchange('vds_category_id', 'vat_and_ait', 'rebate_applicable')
    def _onchange_vds_category(self):
        taxes = self.taxes_id.filtered(lambda t: False)

        if not self.vds_category_id:
            self.taxes_id = taxes
            return

        rebate = self.rebate_applicable
        category = self.vds_category_id

        if self.vat_and_ait == 'including_vat_tax':
            taxes |= rebate and category.rebate_account_tax_id or category.account_tax_id

        elif self.vat_and_ait in ('vat_exclude_tax_include', 'excluding_vat_tax'):
            taxes |= rebate and category.rebate_excluding_account_tax_id or category.excluding_account_tax_id

        elif self.vat_and_ait == 'vat_exempted_tax_include':
            taxes = self.env['account.tax']

        elif self.vat_and_ait == 'vat_include_tax_exempted':
            taxes |= rebate and category.rebate_account_tax_id or category.account_tax_id

        self.taxes_id = taxes

    @api.onchange('tds_category_id')
    def _onchange_tds_category(self):
        for rec in self:
            if rec.tds_category_id:
                rec.tax_rate = rec.tds_category_id.percentage
            else:
                rec.tax_rate = 0



