from odoo import models, fields, api, _
from odoo.exceptions import UserError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    discount_type = fields.Selection([
        ('no_discount', 'No Discount'),
        ('fixed', 'Fixed Amount'),
        ('percentage', 'Percentage')
    ], string='Discount Type', default='no_discount')

    discount_amount = fields.Float(string='Discount Amount')
    discount_percentage = fields.Float(string='Discount Percentage (%)')
    amount_before_discount = fields.Monetary(string='Amount Before Discount',
        compute='_compute_amount_before_discount', store=True)

    @api.depends('order_line.price_subtotal')
    def _compute_amount_before_discount(self):
        """Compute total amount before any discount"""
        for order in self:
            order.amount_before_discount = sum(line.product_qty * line.price_unit for line in order.order_line)

    @api.depends('order_line.price_total', 'discount_type', 'discount_amount', 'discount_percentage')
    def _amount_all(self):
        """Override to include discount calculations"""
        super()._amount_all()
        for order in self:
            if order.state in ['draft', 'sent']:
                order._calculate_and_distribute_discount()

    def _calculate_and_distribute_discount(self):
        """Calculate discount and distribute to existing discount field in lines"""
        if self.discount_type == 'fixed' and self.discount_amount:
            # Fixed amount discount - weighted distribution
            total_before_discount = self.amount_before_discount
            total_discount = min(self.discount_amount, total_before_discount)
            if total_before_discount > 0:
                for line in self.order_line:
                    line_subtotal = line.product_qty * line.price_unit
                    if line_subtotal > 0:
                        # Calculate line's proportion of total
                        line_proportion = line_subtotal / total_before_discount
                        # Calculate discount amount for this line
                        line_discount_amount = total_discount * line_proportion
                        # Convert to percentage and assign to existing discount field
                        line.discount = (line_discount_amount / line_subtotal) * 100
                    else:
                        line.discount = 0.0
            else:
                for line in self.order_line:
                    line.discount = 0.0

        elif self.discount_type == 'percentage' and self.discount_percentage:
            # Percentage discount - equal percentage to all lines
            discount_rate = min(self.discount_percentage, 100)
            for line in self.order_line:
                line.discount = discount_rate
        else:
            # No discount - reset all line discounts
            for line in self.order_line:
                line.discount = 0.0

    def action_apply_discount(self):
        """Manual method to apply discount"""
        self._calculate_and_distribute_discount()
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

    @api.onchange('discount_type', 'discount_amount', 'discount_percentage')
    def onchange_discount(self):
        """Automatically apply discount when values change"""
        if self.state in ['draft', 'sent']:
            self._calculate_and_distribute_discount()

    # @api.model_create_multi
    # def create(self, vals_list):
    #     """Override create to apply discount after creation"""
    #     orders = super().create(vals_list)
    #     for order in orders:
    #         if order.state in ['draft', 'sent']:
    #             order._calculate_and_distribute_discount()
    #     return orders
    #
    # def write(self, vals):
    #     """Override write to apply discount after updates"""
    #     result = super().write(vals)
    #     if any(field in vals for field in ['discount_type', 'discount_amount', 'discount_percentage']):
    #         for order in self:
    #             if order.state in ['draft', 'sent']:
    #                 order._calculate_and_distribute_discount()
    #     return result
