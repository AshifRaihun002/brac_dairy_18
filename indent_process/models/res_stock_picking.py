from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
from datetime import datetime


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    priority = fields.Selection(
        selection_add=[
            ('1', 'Low'), ('2', 'High'), ('3', 'Urgent'),
        ], ondelete={'1': 'set default', '2': 'set default', '3': 'set default'}
    )
    indent_id = fields.Many2one(
        'indent.process',
        string='Indent',
        compute='_compute_indent_id',
        store=True
    )

    is_indent_issue = fields.Boolean(string="Indent Issue", default=False)
    is_indent_transfer = fields.Boolean(string='Is Indent Transfer', default=False)

    @api.depends('move_ids.indent_line_id.indent_id')
    def _compute_indent_id(self):
        for picking in self:
            # Get indent_id from moves
            moves_with_indent = picking.move_ids_without_package.filtered(
                lambda m: m.indent_line_id and m.indent_line_id.indent_id
            )
            if moves_with_indent:
                # Assuming all moves belong to same indent
                picking.indent_id = moves_with_indent[0].indent_line_id.indent_id
            else:
                picking.indent_id = False

    def button_validate(self):
        # Create second picking BEFORE validation for pickings with moves that have indent lines
        for picking in self:
            # Skip if this is a backorder or has backorder characteristics
            if self._is_backorder_picking(picking):
                continue

            # Skip if this picking was created as a second picking
            if picking.is_indent_transfer:
                continue

            # Check if any move in this picking has indent_line_id AND the flags match the condition
            moves_with_indent = picking.move_ids_without_package.filtered(lambda m: m.indent_line_id)
            if moves_with_indent and picking.is_indent_issue and not picking.is_indent_transfer:
                # Create second picking before validating the first one
                self._create_second_picking(picking)

        # Call original button_validate method
        result = super(StockPicking, self).button_validate()

        return result

    def _is_backorder_picking(self, picking):
        """Check if this picking is a backorder"""
        # Method 1: Check if picking has backorder_id field set
        if hasattr(picking, 'backorder_id') and picking.backorder_id:
            return True

        # Method 2: Check origin for backorder keywords
        if picking.origin and any(keyword in picking.origin for keyword in ['Backorder of', 'Backorder', 'backorder']):
            return True

        # Method 3: Check if created from another picking's partial validation
        if picking.name and picking.name.startswith('BO/'):
            return True

        # Method 4: Check if there's a backorder_id field in the model
        if 'backorder_id' in self.env['stock.picking']._fields and picking.backorder_id:
            return True

        return False


    def create_second_picking(self):
        """Public method to create second picking - can be called from button"""
        for picking in self:
            # Check if any move in this picking has indent_line_id
            moves_with_indent = picking.move_ids_without_package.filtered(lambda m: m.indent_line_id)

            if moves_with_indent:
                # Get the indent_id from the first move
                indent_line = moves_with_indent[0].indent_line_id
                if indent_line and indent_line.indent_id:
                    # Pass only the picking - the method will get indent from moves
                    second_picking = self._create_second_picking(picking)
                    if second_picking:
                        return {
                            'name': _('Second Picking'),
                            'type': 'ir.actions.act_window',
                            'res_model': 'stock.picking',
                            'view_mode': 'form',
                            'res_id': second_picking.id,
                            'target': 'current',
                        }

        raise UserError(_("No indent found or second picking could not be created."))



    def _create_second_picking(self, first_picking):
        """Create second picking - takes only one argument (the picking)"""
        # Safety check - don't create second picking if first picking is a backorder
        if self._is_backorder_picking(first_picking):
            return False

        move_lines = []

        # Get moves with indent lines that are actually done (not backordered)
        moves_with_indent = first_picking.move_ids_without_package.filtered(
            lambda m: m.indent_line_id and m.quantity > 0
        )

        if not moves_with_indent:
            raise UserError(_("No moves found with indent lines and done quantities."))

        # Get indent from the first move
        indent = moves_with_indent[0].indent_line_id.indent_id
        if not indent:
            raise UserError(_("No indent found for the moves."))

        # Validate that indent has a location
        if not indent.location_id:
            raise UserError(
                _("Indent does not have a destination location set. Please set the destination location in the indent."))

        # Validate that first picking has source location
        if not first_picking.location_id:
            raise UserError(_("First picking does not have a source location set."))

        for move in moves_with_indent:
            # Only create moves for quantities that were actually processed (not backordered)
            if move.quantity > 0:
                move_vals = {
                    'name': f"{move.product_id.display_name} - Second Transfer",
                    'product_id': move.product_id.id,
                    'product_uom_qty': move.quantity,  # Use actual done quantity
                    'quantity': move.quantity,  # Set done quantity directly
                    'product_uom': move.product_uom.id,
                    'location_id': first_picking.location_dest_id.id,
                    'location_dest_id': indent.location_id.id,
                    'indent_line_id': move.indent_line_id.id,
                }

                if 'unit_rate' in self.env['stock.move']._fields:
                    move_vals['unit_rate'] = getattr(move, 'unit_rate', 0.0)

                move_lines.append((0, 0, move_vals))

        if not move_lines:
            raise UserError(_("No moves to transfer in second picking."))

        # Create second picking with all required fields
        picking_vals = {
            'origin': f"Second Transfer: {first_picking.name}",
            'location_id': first_picking.location_dest_id.id,
            'location_dest_id': indent.location_id.id,
            'picking_type_id': first_picking.picking_type_id.id,
            'company_id': first_picking.company_id.id,
            'move_ids_without_package': move_lines,
            'is_indent_transfer': True,
        }

        # Add indent_id if the field exists in stock.picking
        if 'indent_id' in self.env['stock.picking']._fields:
            picking_vals['indent_id'] = indent.id

        second_picking = self.env['stock.picking'].create(picking_vals)

        # Auto validate the second picking
        if second_picking:
            # Set all quantities as done
            for move in second_picking.move_ids_without_package:
                move.quantity = move.product_uom_qty
            second_picking.action_confirm()

        return second_picking

    # def action_confirm_backorder(self):
    #     """Override the backorder confirmation to create second pickings after backorder is created"""
    #     # Get pickings that need second picking from context
    #     picking_ids = self.env.context.get('pickings_needing_second_picking', [])
    #
    #     # Call original method
    #     result = super(YourBackorderModel, self).action_confirm_backorder()
    #
    #     # Create second pickings after backorder is confirmed
    #     if picking_ids:
    #         pickings = self.env['stock.picking'].browse(picking_ids)
    #         for picking in pickings:
    #             # Only create second picking for the original picking, not the backorder
    #             if not picking.backorder_id and picking.is_indent_issue and not picking.is_indent_transfer:
    #                 picking.with_context(creating_second_picking=True)._create_second_picking(picking)
    #
    #     return result