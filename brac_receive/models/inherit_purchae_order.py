from odoo import models, api, fields, _

class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def _create_picking(self):
        res = super()._create_picking()

        # 🔹 Now, after pickings are created, add your custom Receive Summary logic
        for order in self:
            for picking in order.picking_ids:
                for line in order.order_line:
                    # Check if summary already exists (optional safeguard)

                    if line.product_id.type == 'service' or line.is_addition_cost:
                        continue

                    existing_summary = self.env['receive.summary'].search([
                        ('po_id', '=', order.id),
                        ('po_line_id', '=', line.id),
                        ('picking_id', '=', picking.id),
                    ], limit=1)

                    if not existing_summary:
                        self.env['receive.summary'].create({
                            'product_id': line.product_id.id,
                            'po_id': order.id,
                            'po_line_id': line.id,
                            'picking_id': picking.id,
                            'po_qty': line.product_qty,
                            'uom_id': line.product_uom.id,
                            'received_qty': 0.0,
                            # 'dc_qty': 0.0,
                            'approved_qty': 0.0,
                        })

        return res
