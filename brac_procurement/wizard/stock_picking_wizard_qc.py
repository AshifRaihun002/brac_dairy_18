from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError


class StockPickingQCWizard(models.TransientModel):
    _name = 'stock.picking.qc.wizard'
    _description = 'Stock Picking Quality Control Wizard'

    picking_id = fields.Many2one('stock.picking', string='Picking', required=True)
    qc_line_ids = fields.One2many('stock.picking.qc.wizard.line', 'wizard_id', string='QC Lines')

    @api.model
    def default_get(self, fields):
        res = super(StockPickingQCWizard, self).default_get(fields)
        picking_id = self.env.context.get('active_id')
        if picking_id:
            picking = self.env['stock.picking'].browse(picking_id)
            lines = []
            for move in picking.move_ids:
                lines.append((0, 0, {
                    'product_id': move.product_id.id,
                    'quantity': move.product_uom_qty,
                }))
            res.update({
                'picking_id': picking_id,
                'qc_line_ids': lines,
            })
        return res

    def apply_qc(self):
        self.ensure_one()

        total_pass_qty = total_fail_qty = total_hold_qty = 0
        # total_fail_qty = 0
        # total_hold_qty = 0
        picking_total_qty = sum(self.picking_id.move_ids.mapped('product_uom_qty'))  # Get the total quantity of the picking
        # Loop through QC lines to calculate totals and update picking record
        for line in self.qc_line_ids:
            total_handled_qty = line.pass_quality + line.hold_quality
            if total_handled_qty > line.quantity:
                raise UserError(f"Total handled quantity for {line.product_id.name} exceeds available quantity.")

            self.env['stock.picking.qc.product.line'].create({
                'picking_id': self.picking_id.id,
                'product_id': line.product_id.id,
                'pass_quantity': line.pass_quality,
                'fail_quantity': line.fail_quality,
                'hold_quantity': line.hold_quality,
            })

            # Update stock.move quantities
            for move in self.picking_id.move_ids.filtered(lambda m: m.product_id == line.product_id):
                if move:
                    if line.pass_quality > 0:
                        move.quantity = line.pass_quality
                        move.state = 'assigned'  # Mark as passed
                    else:
                        move.quantity = 0

                    # Update the picking record based on the pass quantity
                    if line.pass_quality:
                        total_pass_qty += line.pass_quality

            if line.fail_quality > 0:
                total_fail_qty += line.fail_quality
            if line.hold_quality > 0:
                total_hold_qty += line.hold_quality

        # Update the stock picking with the calculated quantities
        self.picking_id.pass_quantity = total_pass_qty
        self.picking_id.fail_quantity = total_fail_qty
        self.picking_id.hold_quantity = total_hold_qty
        # self.picking_id.is_qc_process = True

        if total_pass_qty == picking_total_qty:
            self.picking_id.qc_state = 'qc_passed'
        elif total_fail_qty == picking_total_qty:
            self.picking_id.qc_state = 'qc_failed'
        else:
            self.picking_id.qc_state = 'qc_partial'

        # Validate the picking
        # self.picking_id.button_validate()

        # Create backorders for failed and held moves
        if total_fail_qty > 0 or total_hold_qty > 0:
            backorder_vals = {
                'move_ids_without_package': [],
                'location_id': self.picking_id.location_id.id,
                'location_dest_id': self.picking_id.location_dest_id.id,
                'picking_type_id': self.picking_id.picking_type_id.id,
                'origin': self.picking_id.name,
            }

            for move in self.picking_id.move_ids:
                if move.product_uom_qty > 0:
                    backorder_vals['move_ids_without_package'].append((0, 0, {
                        'product_id': move.product_id.id,
                        'product_uom_qty': move.product_uom_qty,
                        'product_uom': move.product_id.uom_id.id,
                        'name': move.product_id.name,
                        'location_id': self.picking_id.location_id.id,
                        'location_dest_id': self.picking_id.location_dest_id.id,
                        'state': 'confirmed',  # Mark as failed or held
                    }))

            # backorder = self.env['stock.picking'].create(backorder_vals)
            # backorder.action_confirm()
            # backorder.button_validate()

        return {'type': 'ir.actions.act_window_close'}


class StockPickingQCWizardLine(models.TransientModel):
    _name = 'stock.picking.qc.wizard.line'
    _description = 'Stock Picking Quality Control Wizard Line'

    wizard_id = fields.Many2one('stock.picking.qc.wizard', string='Wizard', required=True)
    product_id = fields.Many2one('product.product', string='Product', required=True)
    quantity = fields.Float(string='Total Quantity', required=True)
    pass_quality = fields.Float(string='Pass Quantity', required=False)
    hold_quality = fields.Float(string='Hold Quantity', required=False)
    fail_quality = fields.Float(string='Fail Quantity', compute='_compute_fail_quality', store=True)

    @api.depends('pass_quality', 'hold_quality', 'quantity')
    def _compute_fail_quality(self):
        for line in self:
            # Compute the fail quantity as the remaining amount
            remaining_qty = line.quantity - (line.pass_quality + line.hold_quality)
            line.fail_quality = remaining_qty if remaining_qty >= 0 else 0

    @api.onchange('pass_quality', 'hold_quality')
    def _check_total_quantity(self):
        for line in self:
            total_handled_qty = line.pass_quality + line.hold_quality
            if total_handled_qty > line.quantity:
                raise UserError(_("The sum of pass and hold quantities cannot exceed the total quantity."))
