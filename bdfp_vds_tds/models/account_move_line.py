from odoo import fields, models, api, _


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    vat_and_ait = fields.Selection([('including_vat_tax', 'Including VAT and Tax'),
                                    ('excluding_vat_tax', 'Excluding VAT and Tax'),
                                    ('vat_exclude_tax_include', 'VAT Exclude Tax Included'),
                                    ('vat_exempted_tax_include', 'VAT Exempted Tax Included'),
                                    ('vat_include_tax_exempted', 'VAT Included Tax Exempted')],
                                   default='vat_exclude_tax_include', string='VAT & AIT')
    vds_category_id = fields.Many2one('vds.tds.category', string='VDS Category')
    tds_category_id = fields.Many2one('vds.tds.category', string='TDS Category')
    tax_rate = fields.Float('Tax Rate', digits=(16, 2))
    tax_amount = fields.Monetary('Tax Amount', digits=(16, 2), store=True, compute='_compute_tax_amount')
    rebate_applicable = fields.Boolean('Rebate Applicable')
    vat_amount = fields.Monetary(string='VAT amount', compute='_compute_vat_amount', store=True)

    @api.depends('price_subtotal', 'price_total', 'tax_amount')
    def _compute_vat_amount(self):
        for rec in self:
            if rec.vat_and_ait == 'excluding_vat_tax':
                rec.vat_amount = rec.price_total - rec.price_subtotal - rec.tax_amount
            else:
                rec.vat_amount = rec.price_total - rec.price_subtotal

    @api.onchange('vds_category_id', 'rebate_applicable', 'vat_and_ait')
    def _onchange_tax_category(self):
        taxes = self.tax_ids.filtered(lambda t: False)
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

        self.tax_ids = taxes

    @api.onchange('tds_category_id')
    def _onchange_tds_category(self):
        for rec in self:
            if rec.tds_category_id:
                rec.tax_rate = rec.tds_category_id.percentage
            else:
                rec.tax_rate = 0

    @api.depends('tax_rate', 'tds_category_id', 'price_subtotal', 'vat_and_ait', 'tax_ids', 'vds_category_id')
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
                line_amount = line.quantity * line.price_unit
                divisor = (100 - line.tax_rate) if line.tax_rate else 1
                base = (line_amount * 100) / divisor if line_amount else 0.0
                accum_base = base
                line.tax_amount = accum_base * (line.tax_rate / 100.0)

            else:
                line.tax_amount = 0



    @api.depends('quantity', 'discount', 'price_unit', 'tax_ids', 'currency_id', 'tax_amount', 'vat_and_ait')
    def _compute_totals(self):
        AccountTax = self.env['account.tax']
        for line in self:
            if line.display_type not in ('product', 'cogs'):
                line.price_total = line.price_subtotal = False
                continue

            base_line = line.move_id._prepare_product_base_line_for_taxes_computation(line)
            AccountTax._add_tax_details_in_base_line(base_line, line.company_id)

            if line.vat_and_ait == 'excluding_vat_tax':
                line.price_subtotal = base_line['tax_details']['raw_total_excluded_currency'] - line.tax_amount
                line.price_total = base_line['tax_details']['raw_total_included_currency']
                # line.price_tax = line.price_total - line.price_subtotal - line.tax_amount
            else:
                line.price_subtotal = base_line['tax_details']['raw_total_excluded_currency']
                line.price_total = base_line['tax_details']['raw_total_included_currency']
                # line.price_tax = line.price_total - line.price_subtotal



    # def _prepare_product_base_line_for_taxes_computation(self, product_line):
    #     self.ensure_one()
    #     is_invoice = self.is_invoice(include_receipts=True)
    #     sign = self.direction_sign if is_invoice else 1
    #     rate = self.invoice_currency_rate if is_invoice else (
    #         (abs(product_line.amount_currency) / abs(product_line.balance)) if product_line.balance else 0.0
    #     )
    #
    #     if self.vat_and_ait == 'excluding_vat_tax':
    #         per_unit_tax_amount = self.tax_amount / self.quantity if self.quantity else 0.0
    #         return self.env['account.tax']._prepare_base_line_for_taxes_computation(
    #             product_line,
    #             price_unit=product_line.price_unit + per_unit_tax_amount,
    #             quantity=product_line.quantity if is_invoice else 1.0,
    #             discount=product_line.discount if is_invoice else 0.0,
    #             partner_id=product_line.partner_id,
    #             currency_id=product_line.currency_id,
    #             rate=rate,
    #             sign=sign,
    #             special_mode=False if is_invoice else 'total_excluded',
    #         )
    #     else:
    #         return self.env['account.tax']._prepare_base_line_for_taxes_computation(
    #             product_line,
    #             price_unit=product_line.price_unit if is_invoice else product_line.amount_currency,
    #             quantity=product_line.quantity if is_invoice else 1.0,
    #             discount=product_line.discount if is_invoice else 0.0,
    #             partner_id=product_line.partner_id,
    #             currency_id=product_line.currency_id,
    #             rate=rate,
    #             sign=sign,
    #             special_mode=False if is_invoice else 'total_excluded',
    #         )

