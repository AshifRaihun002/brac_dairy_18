# -*- coding: utf-8 -*-

from odoo import models, api, _, fields
from odoo.exceptions import UserError


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _action_done(self, cancel_backorder=False):
        # First, run the standard _action_done. This validates moves,
        # creates stock.move.lines, and updates standard quants.
        res = super(StockMove, self)._action_done(cancel_backorder=cancel_backorder)

        FatSnfQuant = self.env['stock.fat.snf.quant']
        FatSnfMove = self.env['fat.snf.move']

        # We iterate over the *move lines* that were just created/processed
        # We only care about moves for products where tracking is enabled
        tracked_move_lines = self.mapped('move_line_ids').filtered(
            lambda sml: sml.product_id.fat_snf_move_enabled and sml.state == 'done'
        )

        if not tracked_move_lines:
            return res

        for sml in tracked_move_lines:
            product_id = sml.product_id.id
            location_id = sml.location_id
            location_dest_id = sml.location_dest_id
            qty_done = sml.quantity

            # Determine move type
            is_in = location_id.usage != 'internal' and location_dest_id.usage in ('internal','transit')
            is_out = location_id.usage == 'internal' and location_dest_id.usage not in ('internal','transit')
            is_internal = location_id.usage == 'internal' and location_dest_id.usage == 'internal'

            fat_kg_out, snf_kg_out = 0.0, 0.0
            fat_kg_in, snf_kg_in = 0.0, 0.0
            fat_perc, snf_perc = 0.0, 0.0

            if is_in:
                # === INCOMING (Receipts) ===
                # **MODIFIED:** We get exact kg from the user on the stock.move.line
                fat_kg_in = sml.fat_kg
                snf_kg_in = sml.snf_kg

                # Calculate percentages for logging purposes
                if qty_done > 0:
                    fat_perc = (fat_kg_in / qty_done) * 100.0
                    snf_perc = (snf_kg_in / qty_done) * 100.0
                else:
                    fat_perc = 0.0
                    snf_perc = 0.0

                # Update quant in destination location
                FatSnfQuant._update_quant(
                    product_id, location_dest_id.id, qty_done, fat_kg_in, snf_kg_in
                )

            elif is_out:
                # === OUTGOING (Deliveries) ===
                # We calculate percentages based on the source location's average
                source_quant = FatSnfQuant._get_or_create_quant(product_id, location_id.id)

                fat_perc = source_quant.current_fat_percentage
                snf_perc = source_quant.current_snf_percentage

                fat_kg_out = qty_done * (fat_perc / 100.0)
                snf_kg_out = qty_done * (snf_perc / 100.0)

                # Update quant in source location (removing stock)
                FatSnfQuant._update_quant(
                    product_id, location_id.id, -qty_done, -fat_kg_out, -snf_kg_out
                )

            elif is_internal:
                # === INTERNAL TRANSFER ===
                # This is an "OUT" from source and "IN" to destination

                # Step 1: "OUT" from source location (based on avg percentage)
                source_quant = FatSnfQuant._get_or_create_quant(product_id, location_id.id)

                fat_perc = source_quant.current_fat_percentage
                snf_perc = source_quant.current_snf_percentage

                fat_kg_moved = qty_done * (fat_perc / 100.0)
                snf_kg_moved = qty_done * (snf_perc / 100.0)

                FatSnfQuant._update_quant(
                    product_id, location_id.id, -qty_done, -fat_kg_moved, -snf_kg_moved
                )

                # Step 2: "IN" to destination location
                # We use the *calculated* kg from step 1
                FatSnfQuant._update_quant(
                    product_id, location_dest_id.id, qty_done, fat_kg_moved, snf_kg_moved
                )

                # For logging, we use the calculated values
                fat_kg_out, snf_kg_out = fat_kg_moved, snf_kg_moved
                fat_kg_in, snf_kg_in = fat_kg_moved, snf_kg_moved

            else:
                # Other types (adjustments, production) are not handled in this basic logic.
                # We skip creating a fat.snf.move for them.
                continue

            # Create the historical log entry
            FatSnfMove.create({
                'stock_move_line_id': sml.id,
                'quantity_kg_change': qty_done if (is_in or is_internal) else -qty_done,
                'fat_kg_change': fat_kg_in - fat_kg_out,
                'snf_kg_change': snf_kg_in - snf_kg_out,
                'fat_percentage': fat_perc,
                'snf_percentage': snf_perc,
            })

        return res


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    fat_snf_move_enabled = fields.Boolean(
        related='product_id.product_tmpl_id.fat_snf_move_enabled',
        store=True,
    )

    # Fields for user input on incoming moves
    fat_percentage = fields.Float(
        string='Fat %',
        digits=(16, 4),
        help="Percentage for reference. Fat (kg) is used for calculation.",
    )
    snf_percentage = fields.Float(
        string='SNF %',
        digits=(16, 4),
        help="Percentage for reference. SNF (kg) is used for calculation.",
    )

    fat_kg = fields.Float(
        string='Fat (kg)',
        digits='Stock Weight',
    )
    snf_kg = fields.Float(
        string='SNF (kg)',
        digits='Stock Weight',
    )

    is_dairy_receipt = fields.Boolean(
        compute='_compute_is_dairy_receipt'
    )

    @api.depends('location_id.usage', 'location_dest_id.usage', 'fat_snf_move_enabled')
    def _compute_is_dairy_receipt(self):
        """
        Determine if this is an incoming move for a tracked dairy product.
        This is used to show/hide the percentage fields in the view.
        """
        for sml in self:
            sml.is_dairy_receipt = (
                    sml.fat_snf_move_enabled and
                    sml.location_id.usage != 'internal' and
                    sml.location_dest_id.usage == 'internal'
            )

    @api.onchange('quantity', 'fat_kg')
    def _onchange_fat_kg(self):
        """Update percentage if kg is changed."""
        if self.quantity > 0 and self.fat_kg > 0:
            self.fat_percentage = (self.fat_kg / self.quantity) * 100.0

    @api.onchange('quantity', 'snf_kg')
    def _onchange_snf_kg(self):
        """Update percentage if kg is changed."""
        if self.quantity > 0 and self.snf_kg > 0:
            self.snf_percentage = (self.snf_kg / self.quantity) * 100.0

    @api.onchange('quantity', 'fat_percentage')
    def _onchange_fat_percentage(self):
        """Update kg if percentage is changed."""
        if self.quantity > 0 and self.fat_percentage > 0:
            self.fat_kg = self.quantity * (self.fat_percentage / 100.0)

    @api.onchange('quantity', 'snf_percentage')
    def _onchange_snf_percentage(self):
        """Update kg if percentage is changed."""
        if self.quantity > 0 and self.snf_percentage > 0:
            self.snf_kg = self.quantity * (self.snf_percentage / 100.0)

    @api.onchange('product_id')
    def _onchange_product_id_set_defaults(self):
        """
        When product changes on an incoming move,
        pre-fill the default percentages.
        """
        if self.product_id and self.is_dairy_receipt:
            self.fat_percentage = self.product_id.product_tmpl_id.default_fat_percentage
            self.snf_percentage = self.product_id.product_tmpl_id.default_snf_percentage
            # Trigger onchange to calculate default kg based on percentage and qty
            self._onchange_fat_percentage()
            self._onchange_snf_percentage()
        elif not self.is_dairy_receipt:
            self.fat_percentage = 0.0
            self.snf_percentage = 0.0
            self.fat_kg = 0.0
            self.snf_kg = 0.0