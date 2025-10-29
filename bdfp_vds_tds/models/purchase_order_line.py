from odoo import models, fields, api, _
from odoo.tools.float_utils import float_is_zero, float_repr, float_round, float_compare


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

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

    @api.onchange('vds_category_id', 'vat_and_ait')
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


# class AccountTax(models.Model):
#     _inherit = 'account.tax'

    # @api.model
    # def _get_tax_totals_summary(self, base_lines, currency, company, cash_rounding=None):
    #     tax_totals_summary = super()._get_tax_totals_summary(base_lines, currency, company, cash_rounding)
    #
    #
    #
    #     return tax_totals_summary

    # def _get_tax_details(
    #     self,
    #     price_unit,
    #     quantity,
    #     precision_rounding=0.01,
    #     rounding_method='round_per_line',
    #     product=None,
    #     special_mode=False,
    #     manual_tax_amounts=None,
    #     filter_tax_function=None,
    # ):
    #     """ Compute the tax/base amounts for the current taxes.
    #
    #     [!] Mirror of the same method in account_tax.js.
    #     PLZ KEEP BOTH METHODS CONSISTENT WITH EACH OTHERS.
    #
    #     :param price_unit:          The price unit of the line.
    #     :param quantity:            The quantity of the line.
    #     :param precision_rounding:  The rounding precision for the 'round_per_line' method.
    #     :param rounding_method:     'round_per_line' or 'round_globally'.
    #     :param product:             The product of the line.
    #     :param special_mode:        Indicate a special mode for the taxes computation.
    #                         * total_excluded: The initial base of computation excludes all price-included taxes.
    #                         Suppose a tax of 21% price included. Giving 100 with special_mode = 'total_excluded'
    #                         will give you the same as 121 without any special_mode.
    #                         * total_included: The initial base of computation is the total with taxes.
    #                         Suppose a tax of 21% price excluded. Giving 121 with special_mode = 'total_included'
    #                         will give you the same as 100 without any special_mode.
    #                         Note: You can only expect accurate symmetrical taxes computation with not rounded price_unit
    #                         as input and 'round_globally' computation. Otherwise, it's not guaranteed.
    #     :param manual_tax_amounts:  A dictionary mapping a tax_id to a custom tax/base amount.
    #     :param filter_tax_function: Optional function to filter out some taxes from the computation.
    #     :return: A dict containing:
    #         'evaluation_context':       The evaluation_context parameter.
    #         'taxes_data':               A list of dictionaries, one per tax containing:
    #             'tax':                      The tax record.
    #             'base':                     The base amount of this tax.
    #             'tax_amount':               The tax amount of this tax.
    #         'total_excluded':           The total without tax.
    #         'total_included':           The total with tax.
    #     """
    #     def add_tax_amount_to_results(tax, tax_amount):
    #         taxes_data[tax.id]['tax_amount'] = tax_amount
    #         if rounding_method == 'round_per_line':
    #             taxes_data[tax.id]['tax_amount'] = float_round(taxes_data[tax.id]['tax_amount'], precision_rounding=precision_rounding)
    #         if tax.has_negative_factor:
    #             reverse_charge_taxes_data[tax.id]['tax_amount'] = -taxes_data[tax.id]['tax_amount']
    #         sorted_taxes._propagate_extra_taxes_base(tax, taxes_data, special_mode=special_mode)
    #
    #     def eval_tax_amount(tax_amount_function, tax):
    #         is_already_computed = 'tax_amount' in taxes_data[tax.id]
    #         if is_already_computed:
    #             return
    #
    #         if manual_tax_amounts and str(tax.id) in manual_tax_amounts:
    #             tax_amount = manual_tax_amounts[str(tax.id)]['tax_amount_currency']
    #         else:
    #             tax_amount = tax_amount_function(
    #                 taxes_data[tax.id]['batch'],
    #                 raw_base + taxes_data[tax.id]['extra_base_for_tax'],
    #                 evaluation_context,
    #             )
    #         if tax_amount is not None:
    #             add_tax_amount_to_results(tax, tax_amount)
    #
    #     def prepare_tax_extra_data(tax, **kwargs):
    #         if special_mode == 'total_included':
    #             price_include = True
    #         elif special_mode == 'total_excluded':
    #             price_include = False
    #         else:
    #             price_include = tax.price_include
    #         return {
    #             **kwargs,
    #             'tax': tax,
    #             'price_include': price_include,
    #             'extra_base_for_tax': 0.0,
    #             'extra_base_for_base': 0.0,
    #         }
    #
    #     # Flatten the taxes, order them and filter them if necessary.
    #     batching_results = self._batch_for_taxes_computation(special_mode=special_mode, filter_tax_function=filter_tax_function)
    #     sorted_taxes = batching_results['sorted_taxes']
    #     taxes_data = {}
    #     reverse_charge_taxes_data = {}
    #     for tax in sorted_taxes:
    #         taxes_data[tax.id] = prepare_tax_extra_data(
    #             tax,
    #             group=batching_results['group_per_tax'].get(tax.id),
    #             batch=batching_results['batch_per_tax'][tax.id],
    #         )
    #         if tax.has_negative_factor:
    #             reverse_charge_taxes_data[tax.id] = {
    #                 **taxes_data[tax.id],
    #                 'is_reverse_charge': True,
    #             }
    #
    #     raw_base = quantity * price_unit
    #     if rounding_method == 'round_per_line':
    #         raw_base = float_round(raw_base, precision_rounding=precision_rounding)
    #
    #     evaluation_context = {
    #         'product': sorted_taxes._eval_taxes_computation_turn_to_product_values(product=product),
    #         'price_unit': price_unit,
    #         'quantity': quantity,
    #         'raw_base': raw_base,
    #         'special_mode': special_mode,
    #     }
    #
    #     # Define the order in which the taxes must be evaluated.
    #     # Fixed taxes are computed directly because they could affect the base of a price included batch right after.
    #     # Suppose:
    #     # t1: fixed tax of 1, include base amount
    #     # t2: 21% price included tax
    #     # If the price unit is 121, the base amount of t1 is computed as 121 / 1.1 = 110
    #     # With special_mode = 'total_excluded', 110 is provided as price unit.
    #     # To compute the base amount of t2, we need to add back the tax amount of t1.
    #     for tax in reversed(sorted_taxes):
    #         eval_tax_amount(tax._eval_tax_amount_fixed_amount, tax)
    #
    #     # Then, let's travel the batches in the reverse order and process the price-included taxes.
    #     for tax in reversed(sorted_taxes):
    #         if taxes_data[tax.id]['price_include']:
    #             eval_tax_amount(tax._eval_tax_amount_price_included, tax)
    #
    #     # Then, let's travel the batches in the normal order and process the price-excluded taxes.
    #     for tax in sorted_taxes:
    #         if not taxes_data[tax.id]['price_include']:
    #             eval_tax_amount(tax._eval_tax_amount_price_excluded, tax)
    #
    #     # Mark the base to be computed in the descending order. The order doesn't matter for no special mode or 'total_excluded' but
    #     # it must be in the reverse order when special_mode is 'total_included'.
    #     for tax in reversed(sorted_taxes):
    #         tax_data = taxes_data[tax.id]
    #         if 'tax_amount' not in tax_data:
    #             continue
    #
    #         # Base amount.
    #         tax_id_str = str(tax.id)
    #         if manual_tax_amounts and 'base_amount_currency' in manual_tax_amounts.get(tax_id_str, {}):
    #             base = manual_tax_amounts[tax_id_str]['base_amount_currency']
    #         else:
    #             total_tax_amount = sum(taxes_data[other_tax.id]['tax_amount'] for other_tax in tax_data['batch'])
    #             total_tax_amount += sum(
    #                 reverse_charge_taxes_data[other_tax.id]['tax_amount']
    #                 for other_tax in taxes_data[tax.id]['batch']
    #                 if other_tax.has_negative_factor
    #             )
    #             base = raw_base + tax_data['extra_base_for_base']
    #             if tax_data['price_include'] and special_mode in (False, 'total_included'):
    #                 base -= total_tax_amount
    #         tax_data['base'] = base
    #
    #         # Reverse charge.
    #         if tax.has_negative_factor:
    #             reverse_charge_tax_data = reverse_charge_taxes_data[tax.id]
    #             reverse_charge_tax_data['base'] = base
    #
    #     taxes_data_list = []
    #     for tax_data in taxes_data.values():
    #         if 'tax_amount' in tax_data:
    #             taxes_data_list.append(tax_data)
    #             tax = tax_data['tax']
    #             if tax.has_negative_factor:
    #                 taxes_data_list.append(reverse_charge_taxes_data[tax.id])
    #
    #     if taxes_data_list:
    #         total_excluded = taxes_data_list[0]['base']
    #         tax_amount = sum(tax_data['tax_amount'] for tax_data in taxes_data_list)
    #         total_included = total_excluded + tax_amount
    #     else:
    #         total_included = total_excluded = raw_base
    #
    #     return {
    #         'total_excluded': total_excluded,
    #         'total_included': total_included,
    #         'taxes_data': [
    #             {
    #                 'tax': tax_data['tax'],
    #                 'group': batching_results['group_per_tax'].get(tax_data['tax'].id) or self.env['account.tax'],
    #                 'batch': batching_results['batch_per_tax'][tax_data['tax'].id],
    #                 'tax_amount': tax_data['tax_amount'],
    #                 'base_amount': tax_data['base'],
    #                 'is_reverse_charge': tax_data.get('is_reverse_charge', False),
    #             }
    #             for tax_data in taxes_data_list
    #         ],
    #     }



