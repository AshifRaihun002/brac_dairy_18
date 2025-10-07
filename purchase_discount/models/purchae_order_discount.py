from odoo import models, fields, api, _
from odoo.exceptions import UserError,ValidationError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    discount_type = fields.Selection([
        ('no_discount', 'No Discount'),
        ('fixed', 'Fixed Amount'),
        ('percentage', 'Percentage'),
        ('global', 'Global Discount')
    ], string='Discount Type', default='no_discount')

    discount_amount = fields.Float(string='Discount Amount')
    discount_percentage = fields.Float(string='Discount Percentage (%)')
    amount_before_discount = fields.Monetary(string='Amount Before Discount',
                                             compute='_compute_amount_before_discount', store=True)

    is_direct_purchase_limit_exceeded = fields.Boolean(
        string='Limit Exceeded',
        compute='_compute_direct_purchase_limit',
        store=False
    )
    direct_purchase_limit_display = fields.Char(
        string='Direct Purchase Limit',
        compute='_compute_direct_purchase_limit_display'
    )

    def _compute_direct_purchase_limit_display(self):
        """Compute display value for direct purchase limit"""
        for order in self:
            if order.procurement_method == 'direct_purchase':
                limit = self.env['direct.purchase.config'].get_direct_purchase_limit()
                order.direct_purchase_limit_display = "%s %.2f" % (
                    order.currency_id.symbol, limit
                )
            else:
                order.direct_purchase_limit_display = ""

    def _get_discount_product(self):
        """Fetch discount product (service type)."""
        discount_product = self.env['product.product'].search([('default_code', '=', 'DISCOUNT')], limit=1)
        if not discount_product:
            raise UserError(_("Please create a Discount product with Internal Reference 'DISCOUNT' (service type)."))
        return discount_product

    @api.depends('order_line.price_subtotal', 'order_line.is_global_discount_line')
    def _compute_amount_before_discount(self):
        """Compute total amount before any discount (exclude global discount lines)"""
        for order in self:
            order.amount_before_discount = sum(
                line.product_qty * line.price_unit
                for line in order.order_line
                if not line.is_global_discount_line
            )

    @api.depends('order_line.price_total', 'discount_type', 'discount_amount', 'discount_percentage')
    def _amount_all(self):
        """Compute total amounts, excluding discount creation logic."""
        super(PurchaseOrder, self)._amount_all()

    # def _calculate_and_distribute_discount(self):
    #     """Calculate discount and distribute or add global discount line"""
    #     discount_lines = self.order_line.filtered(lambda l: l.is_global_discount_line)
    #     if discount_lines:
    #         discount_lines.unlink()
    #
    #     if self.discount_type == 'fixed' and self.discount_amount:
    #         total_before_discount = self.amount_before_discount
    #         total_discount = min(self.discount_amount, total_before_discount)
    #         if total_before_discount > 0:
    #             for line in self.order_line:
    #                 if not line.is_global_discount_line:
    #                     line_subtotal = line.product_qty * line.price_unit
    #                     if line_subtotal > 0:
    #                         line_proportion = line_subtotal / total_before_discount
    #                         line_discount_amount = total_discount * line_proportion
    #                         line.discount = (line_discount_amount / line_subtotal) * 100
    #                     else:
    #                         line.discount = 0.0
    #         else:
    #             for line in self.order_line:
    #                 line.discount = 0.0
    #
    #     elif self.discount_type == 'percentage' and self.discount_percentage:
    #         discount_rate = min(self.discount_percentage, 100)
    #         for line in self.order_line:
    #             if not line.is_global_discount_line:
    #                 line.discount = discount_rate
    #
    #     elif self.discount_type == 'global' and self.discount_amount:
    #         discount_product = self._get_discount_product()
    #         discount_value = -abs(self.discount_amount)
    #
    #         if self.id:
    #             # ✅ Order exists in DB → safe to use create()
    #             self.env['purchase.order.line'].create({
    #                 'order_id': self.id,
    #                 'product_id': discount_product.id,
    #                 'name': _('Global Discount'),
    #                 'product_qty': 1,
    #                 'product_uom': discount_product.uom_id.id,
    #                 'price_unit': discount_value,
    #                 'is_global_discount_line': True,
    #             })
    #         else:
    #             # ⚡ Order not saved yet (onchange) → use .new()
    #             new_line = self.order_line.new({
    #                 'product_id': discount_product.id,
    #                 'name': _('Global Discount'),
    #                 'product_qty': 1,
    #                 'product_uom': discount_product.uom_id.id,
    #                 'price_unit': discount_value,
    #                 'is_global_discount_line': True,
    #             })
    #             self.order_line += new_line
    #
    #     else:
    #         for line in self.order_line:
    #             if not line.is_global_discount_line:
    #                 line.discount = 0.0
    def _calculate_and_distribute_discount(self):
        """Calculate and apply discounts (fixed, percentage, global) safely."""
        for order in self:
            # Find any existing discount line
            discount_line = order.order_line.filtered(lambda l: l.is_global_discount_line)

            if order.discount_type == 'fixed' and order.discount_amount:
                total_before_discount = order.amount_before_discount
                total_discount = min(order.discount_amount, total_before_discount)
                if total_before_discount > 0:
                    for line in order.order_line:
                        if not line.is_global_discount_line:
                            line_subtotal = line.product_qty * line.price_unit
                            if line_subtotal > 0:
                                proportion = line_subtotal / total_before_discount
                                discount_value = total_discount * proportion
                                line.discount = (discount_value / line_subtotal) * 100
                            else:
                                line.discount = 0.0
                else:
                    for line in order.order_line:
                        line.discount = 0.0

                # Remove global discount line if exists
                if discount_line:
                    discount_line.unlink()

            elif order.discount_type == 'percentage' and order.discount_percentage:
                discount_rate = min(order.discount_percentage, 100)
                for line in order.order_line:
                    if not line.is_global_discount_line:
                        line.discount = discount_rate

                # Remove global discount line if exists
                if discount_line:
                    discount_line.unlink()

            elif order.discount_type == 'global' and order.discount_amount:
                discount_product = order._get_discount_product()
                discount_value = -abs(order.discount_amount)

                if discount_line:
                    # ✅ Update existing global discount line
                    discount_line.write({'price_unit': discount_value})
                else:
                    # ✅ Create new one if not already present
                    if order.id:
                        order.env['purchase.order.line'].create({
                            'order_id': order.id,
                            'product_id': discount_product.id,
                            'name': _('Global Discount'),
                            'product_qty': 1,
                            'product_uom': discount_product.uom_id.id,
                            'price_unit': discount_value,
                            'is_global_discount_line': True,
                        })
                    else:
                        new_line = order.order_line.new({
                            'product_id': discount_product.id,
                            'name': _('Global Discount'),
                            'product_qty': 1,
                            'product_uom': discount_product.uom_id.id,
                            'price_unit': discount_value,
                            'is_global_discount_line': True,
                        })
                        order.order_line += new_line

            else:
                # No discount type selected → reset everything
                for line in order.order_line:
                    if not line.is_global_discount_line:
                        line.discount = 0.0
                if discount_line:
                    discount_line.unlink()

    def action_apply_discount(self):
        """Manual method to apply discount"""
        self._calculate_and_distribute_discount()


    # @api.onchange('discount_type', 'discount_amount', 'discount_percentage')
    # def onchange_discount(self):
    #     """Automatically apply discount when values change"""
    #     if self.state in ['draft', 'sent']:
    #         self._calculate_and_distribute_discount()

    @api.depends('amount_total', 'procurement_method')
    def _compute_direct_purchase_limit(self):
        """Compute if direct purchase limit is exceeded"""
        for order in self:
            if order.procurement_method == 'direct_purchase':
                limit = self.env['direct.purchase.config'].get_direct_purchase_limit()
                # Only check if limit exists (config is active), otherwise no limit exceeded
                order.is_direct_purchase_limit_exceeded = limit and order.amount_total > limit
            else:
                order.is_direct_purchase_limit_exceeded = False

    @api.constrains('amount_total', 'procurement_method')
    def _check_direct_purchase_limit(self):
        """Validate direct purchase limit on save/confirm - Only when active model is purchase.order"""
        for order in self:
            if order.procurement_method == 'direct_purchase':
                limit = self.env['direct.purchase.config'].get_direct_purchase_limit()
                # Only check limit if a valid limit exists (config is found and active)
                if limit and order.amount_total > limit:
                    raise ValidationError(_(
                        "Direct Purchase total amount (%s %.2f) exceeds the configured limit (%s %.2f).\n"
                        "Please reduce the amount or change procurement method."
                    ) % (order.currency_id.symbol, order.amount_total,
                         order.currency_id.symbol, limit))

class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    is_global_discount_line = fields.Boolean(string="Is Global Discount Line", default=False)
