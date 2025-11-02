from odoo import models, api, fields, _

class StockBackorderConfirmation(models.TransientModel):
    _inherit = 'stock.backorder.confirmation'

    def process(self):
        # 🔹 Step 1: Call the original logic first
        res = super().process()

        # 🔹 Step 2: Identify backorders created during the process
        pickings_to_validate = self.env.context.get('button_validate_picking_ids')
        if pickings_to_validate:
            validated_pickings = self.env['stock.picking'].browse(pickings_to_validate)
            backorders = validated_pickings.mapped('backorder_id')

            # 🔹 Step 3: Create or update Receive Summary entries for failed items
            if backorders:
                self._create_failed_receive_summaries(backorders)

        return res

    def _create_failed_receive_summaries(self, backorders):
        """Create Receive Summary entries for failed QC quantities only."""
        ReceiveSummary = self.env['receive.summary']

        for picking in backorders:
            # Get failed quality checks for this picking
            failed_checks = picking.check_ids.filtered(lambda c: c.quality_state == 'fail')

            if not failed_checks:
                continue

            for check in failed_checks:
                move = check.move_line_id.move_id
                purchase_line = move.purchase_line_id
                order = purchase_line.order_id if purchase_line else False

                if not order or not purchase_line:
                    continue

                # Skip service and addition cost products
                if purchase_line.product_id.type == 'service' or getattr(purchase_line, 'is_addition_cost', False):
                    continue

                # Check if summary already exists
                existing_summary = ReceiveSummary.search([
                    ('po_id', '=', order.id),
                    ('po_line_id', '=', purchase_line.id),
                    ('picking_id', '=', picking.id),
                    ('product_id', '=', purchase_line.product_id.id),
                ], limit=1)

                fail_qty = check.qty_line or 0.0

                if existing_summary:
                    # ✅ Update existing summary: accumulate failed qty
                    existing_summary.fail_qty += fail_qty
                else:
                    # ✅ Create a new receive summary only for failed qty
                    ReceiveSummary.create({
                        'product_id': purchase_line.product_id.id,
                        'po_id': order.id,
                        'po_line_id': purchase_line.id,
                        'picking_id': picking.id,
                        'po_qty': purchase_line.product_qty,
                        'uom_id': purchase_line.product_uom.id,
                        'received_qty': 0.0,
                        # 'dc_qty': 0.0,
                        'approved_qty': 0.0,
                        'fail_qty': fail_qty,
                    })
