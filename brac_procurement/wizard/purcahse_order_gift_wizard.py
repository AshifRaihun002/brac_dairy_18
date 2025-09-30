# models/wizard.py
from odoo import models, fields, api, _
from odoo.exceptions import UserError


class PurchaseGiftSelectionWizard(models.TransientModel):
    _name = 'purchase.gift.selection.wizard'
    _description = 'Select Gift Product'

    order_id = fields.Many2one('purchase.order', string='Purchase Order', required=True)
    gift_product_id = fields.Many2one(
        'product.product',
        string='Gift Product',
        domain="[('is_gift', '=', True)]",
        required=True
    )
    quantity = fields.Float(string='Quantity', default=1.0)

    def action_add_gift(self):
        """Add the selected gift product to the purchase order"""
        self.ensure_one()

        if not self.gift_product_id.is_gift:
            raise UserError(_("Selected product is not marked as a gift product."))

        # Create the gift order line
        self.env['purchase.order.line'].create({
            'order_id': self.order_id.id,
            'product_id': self.gift_product_id.id,
            'product_qty': self.quantity,
            'product_uom': self.gift_product_id.uom_id.id,
            'is_gift': True,
            'price_unit': 0.0,
            'name': f"Gift: {self.gift_product_id.name}",
            'date_planned': self.order_id.date_planned,
        })

        return {'type': 'ir.actions.act_window_close'}