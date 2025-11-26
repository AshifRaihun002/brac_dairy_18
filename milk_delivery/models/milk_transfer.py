from odoo import fields, models, api
from odoo.exceptions import UserError
import re


class MilkTransfer(models.Model):
    _name = 'milk.transfer'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = 'Milk Transfer'
    _rec_name = 'name'
    _order = 'id desc'

    name = fields.Char(
        string="Challan No",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: "New"
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                # Get company for potential company-specific sequence
                company = self.env['res.company'].sudo().browse(vals.get('chilling_center_id')) or self.env.company
                clean_name = re.sub(r'[^\w\s]', ' ', company.name)
                words = [word.strip() for word in clean_name.split() if word.strip()]
                # Generate company prefix from company name initials
                company_prefix = ''.join(word[0].upper() for word in words if word)
                # company_prefix = ''.join(word[0] for word in company.name.split() if word).upper()

                # Get the base sequence number with date formatting
                seq = self.env['ir.sequence'].next_by_code('milk.transfer.seq') or 'CHALLAN-202509-0001'

                # Replace the REQ prefix with REQ-{company_prefix} in the sequence
                if seq.startswith('CHALAN-'):
                    vals['name'] = seq.replace('CHALAN-', f'CHALAN-{company_prefix}-', 1)
                else:
                    # Fallback if sequence format is unexpected
                    vals['name'] = f"CHALAN-{company_prefix}-{seq}"

        return super().create(vals_list)

    def action_print_report(self):
        return self.env.ref('milk_delivery.action_milk_transfer_report').report_action(self)

    # Stock Picking fields
    picking_id = fields.Many2one('stock.picking', string="Stock Transfer", readonly=True)
    reverse_picking_id = fields.Many2one('stock.picking', string="Reverse Transfer", readonly=True)
    picking_state = fields.Selection(related='picking_id.state', string="Transfer Status", readonly=True)
    overall_transfer_state = fields.Selection([
        ('draft', 'Draft'),
        ('waiting', 'Waiting Another Move'),
        ('confirmed', 'Waiting Availability'),
        ('assigned', 'Ready'),
        ('partial', 'Partially Done'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
        ('mixed', 'Mixed States')
    ], string="Overall Status", default='draft', compute='_compute_overall_transfer_state', store=True)
    has_backorders = fields.Boolean(string="Has Backorders", compute='_compute_has_backorders', store=True)
    backorder_count = fields.Integer(string="Backorder Count", compute='_compute_has_backorders', store=True)

    # Invoice fields
    invoice_ids = fields.Many2many(
        'account.move',
        'milk_transfer_invoice_rel',
        'transfer_id',
        'invoice_id',
        string='Invoices',
        readonly=True,
        copy=False
    )
    invoice_count = fields.Integer(
        string='Invoice Count',
        compute='_compute_invoice_count',
        store=True
    )
    invoice_status = fields.Selection([
        ('no', 'Nothing to Invoice'),
        ('to_invoice', 'To Invoice'),
        ('invoiced', 'Fully Invoiced')
    ], string='Invoice Status', compute='_compute_invoice_status', store=True, readonly=True, copy=False, default='no')


    @api.depends('invoice_ids', 'invoice_ids.state')
    def _compute_invoice_count(self):
        """Compute the number of invoices linked to this transfer"""
        for record in self:
            record.invoice_count = len(record.invoice_ids)

    @api.depends('overall_transfer_state', 'invoice_ids', 'invoice_ids.state')
    def _compute_invoice_status(self):
        """Compute invoice status based on transfer state and invoices"""
        for record in self:
            if record.overall_transfer_state != 'done':
                record.invoice_status = 'no'
            elif record.invoice_ids:
                # Check if any invoice is not cancelled
                active_invoices = record.invoice_ids.filtered(lambda inv: inv.state != 'cancel')
                if active_invoices:
                    record.invoice_status = 'invoiced'
                else:
                    record.invoice_status = 'to_invoice'
            else:
                record.invoice_status = 'to_invoice'

    @api.depends('picking_id', 'picking_id.backorder_ids', 'picking_id.backorder_ids.state', 'picking_id.state')
    def _compute_overall_transfer_state(self):
        """Compute overall transfer state considering all pickings and backorders.
        Also sets closing_stock_ltr when state becomes 'done'."""
        for record in self:
            if not record.picking_id:
                record.overall_transfer_state = 'draft'
                continue

            # Store old state to detect changes
            old_state = record.overall_transfer_state

            # Get all related pickings
            all_pickings = record.picking_id
            if record.picking_id.backorder_ids:
                all_pickings |= record.picking_id.backorder_ids

            # If this picking is itself a backorder, get the original and all backorders
            if record.picking_id.backorder_id:
                original_picking = record.picking_id.backorder_id
                all_backorders = original_picking.backorder_ids
                all_pickings = original_picking | all_backorders

            if len(all_pickings) == 1:
                # Single picking - use its state
                record.overall_transfer_state = all_pickings.state
            else:
                # Multiple pickings - determine overall state
                states = set(all_pickings.mapped('state'))

                if len(states) == 1:
                    # All pickings have the same state
                    record.overall_transfer_state = states.pop()
                elif 'done' in states and len(states) == 2:
                    # Some done, some other state - check if it's partial completion
                    if any(state in ['draft', 'confirmed', 'assigned'] for state in states):
                        record.overall_transfer_state = 'partial'
                    else:
                        record.overall_transfer_state = 'mixed'
                elif 'done' in states:
                    # At least one is done, others are not
                    record.overall_transfer_state = 'partial'
                else:
                    # Mixed states, none done
                    record.overall_transfer_state = 'mixed'

            # When state changes to 'done', set closing_stock_ltr to actual remaining stock
            if old_state != 'done' and record.overall_transfer_state == 'done':
                milk_product = self.env['product.product'].sudo().search([('is_milk', '=', True)], limit=1)
                if milk_product and record.default_location_id:
                    quants = self.env['stock.quant'].sudo().search([
                        ('product_id', '=', milk_product.id),
                        ('location_id', 'child_of', record.default_location_id.id)
                    ])
                    current_stock = sum(quants.mapped('quantity')) or 0.0
                    record.closing_stock_ltr = current_stock

    @api.depends('picking_id', 'picking_id.backorder_ids', 'picking_id.backorder_ids.state')
    def _compute_has_backorders(self):
        """Compute if there are pending backorders for this transfer"""
        for record in self:
            if record.picking_id:
                # Get all related pickings
                all_pickings = record.picking_id
                if record.picking_id.backorder_ids:
                    all_pickings |= record.picking_id.backorder_ids

                # If this picking is itself a backorder, get the original and all backorders
                if record.picking_id.backorder_id:
                    original_picking = record.picking_id.backorder_id
                    all_backorders = original_picking.backorder_ids
                    all_pickings = original_picking | all_backorders

                # Only count pending backorders (not done or cancelled)
                pending_pickings = all_pickings.filtered(lambda p: p.state not in ['done', 'cancel'])

                # Check if we actually have backorders (more than one picking exists)
                has_multiple_pickings = len(all_pickings) > 1

                if has_multiple_pickings:
                    # Count only pending backorders
                    if record.picking_id.backorder_id:
                        # This is a backorder, count all pending pickings except completed ones
                        record.backorder_count = len(pending_pickings)
                    else:
                        # This is the original, count only pending backorders
                        pending_backorders = record.picking_id.backorder_ids.filtered(
                            lambda p: p.state not in ['done', 'cancel'])
                        record.backorder_count = len(pending_backorders)

                    # Only show backorders if there are actually pending ones
                    record.has_backorders = record.backorder_count > 0
                else:
                    record.backorder_count = 0
                    record.has_backorders = False
            else:
                record.backorder_count = 0
                record.has_backorders = False

    def action_create_stock_transfer(self):
        """Create stock picking for milk transfer"""
        if self.picking_id:
            raise UserError("Stock transfer already created for this milk transfer.")

        # Calculate total quantity
        total_quantity = (
            (self.chamber_fc_quantity_ltr or 0)
            + (self.chamber_mc_quantity_ltr or 0)
            + (self.chamber_rc_quantity_ltr or 0)
        )
        # Convert liters to kg using CLR-based formula: ltr_qty * ((clr/1000) + 1)
        clr = self.clr_chilling or 0
        total_quantity_in_kg = total_quantity * ((clr / 1000) + 1)

        if total_quantity <= 0:
            raise UserError("Please enter chamber quantities before creating stock transfer.")
        
        if clr is None or clr <= 0:
            raise UserError("CLR at Chilling Center must be greater than zero to create stock transfer.")

        if self.acidity_chilling is None or self.acidity_chilling <= 0:
            raise UserError("Acidity at Chilling Center must be greater than zero to create stock transfer.")

        if self.fat_chilling_percent is None or self.fat_chilling_percent <= 0:
            raise UserError("Fat % at Chilling Center must be greater than zero to create stock transfer.")

        if not self.alc_cob_chilling:
            raise UserError("Alc/Cob Chilling test result must be selected before creating stock transfer.")

        if not self.tanker_out_time:
            raise UserError("Dispatch Time (Tanker Out Time) must be set before creating stock transfer.")

        if total_quantity > (self.previous_stock_ltr or 0):
            raise UserError("Total quantity cannot be greater than Remaining stock.")

        # Find milk product - raise error if not found
        milk_product = self.env['product.product'].sudo().search([('is_milk', '=', True)], limit=1)

        if not milk_product:
            raise UserError(
                "Milk product not found. Please create a milk product with default code 'MILK' or name containing 'milk'.")

        # Always use litre quantity for transfer
        move_qty = total_quantity
        move_uom = milk_product.uom_id.id if milk_product.uom_id else False

        # Get source and destination locations
        source_location = self.default_location_id if self.warehouse_id else None
        if not source_location:
            raise UserError("Please select a warehouse or configure the warehouse stock location.")

        dest_location = self.chilling_center_id.milk_transit_location_id
        if not dest_location:
            raise UserError("Please configure Milk Transit Location in the company settings.")
        #
        # Ensure the destination location belongs to the same company or has no company
        if dest_location.company_id and dest_location.company_id != self.chilling_center_id:
            # Try to find a transit location that matches the company or has no company
            dest_location = self.env['stock.location'].search([
                ('usage', '=', 'transit'),
                '|',
                ('company_id', '=', self.chilling_center_id.id),
                ('company_id', '=', False)
            ], limit=1)

            if not dest_location:
                raise UserError(
                    f"No suitable transit location found for company '{self.chilling_center_id.name}'. "
                    f"Please configure a Milk Transit Location for this company or create a shared transit location."
                )

        # Get internal transfer picking type for the warehouse
        picking_type = self.warehouse_id.int_type_id if self.warehouse_id else None
        if not picking_type:
            picking_type = self.env['stock.picking.type'].search([
                ('code', '=', 'internal'),
                ('warehouse_id', '=', self.warehouse_id.id if self.warehouse_id else False)
            ], limit=1)

        if not picking_type:
            picking_type = self.env['stock.picking.type'].search([('code', '=', 'internal')], limit=1)

        if not picking_type:
            raise UserError("No internal transfer picking type found. Please configure warehouse operations.")

        # Create stock picking for internal transfer with proper company context
        picking_vals = {
            'picking_type_id': picking_type.id,
            'location_id': source_location.id,
            'location_dest_id': dest_location.id,
            'origin': self.name,
            'move_type': 'direct',
            'company_id': self.chilling_center_id.id,
        }

        # Create picking with company context to ensure all related records use the same company
        picking = self.env['stock.picking'].with_company(self.chilling_center_id.id).create(picking_vals)

        # Create stock move
        move_vals = {
            'name': f'Milk Transfer - {self.name}',
            'product_id': milk_product.id,
            'product_uom_qty': move_qty,
            'product_uom': move_uom,
            'picking_id': picking.id,
            'location_id': source_location.id,
            'location_dest_id': dest_location.id,
            'state': 'draft',
            'company_id': self.chilling_center_id.id,
        }

        self.env['stock.move'].with_company(self.chilling_center_id.id).create(move_vals)

        # Link the picking to milk transfer
        self.picking_id = picking.id
        self.closing_stock_ltr = self.previous_stock_ltr - total_quantity

        # Confirm and validate the picking to make it ready for transfer
        picking.action_confirm()
        picking.action_assign()
        if picking.state == 'assigned':
            picking.button_validate()
            # self.tanker_requisition_id.state = 'transferred'

        return {
            'type': 'ir.actions.act_window',
            'name': 'Internal Transfer',
            'res_model': 'stock.picking',
            'res_id': picking.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_view_stock_transfer(self):
        """View the related stock picking and any backorders"""
        if not self.picking_id:
            raise UserError("No stock transfer found for this milk transfer.")

        # Get all related pickings (original + backorders + reverse if exists)
        pickings = self.picking_id
        if self.picking_id.backorder_ids:
            pickings |= self.picking_id.backorder_ids

        # Add reverse picking if it exists
        if self.reverse_picking_id:
            pickings |= self.reverse_picking_id

        # Also check if this picking is itself a backorder
        if self.picking_id.backorder_id:
            original_picking = self.picking_id.backorder_id
            all_backorders = original_picking.backorder_ids
            pickings = original_picking | all_backorders
            # Add reverse picking to backorder scenario too
            if self.reverse_picking_id:
                pickings |= self.reverse_picking_id

        if len(pickings) == 1:
            # Single picking - show form view
            return {
                'type': 'ir.actions.act_window',
                'name': 'Stock Transfer',
                'res_model': 'stock.picking',
                'res_id': pickings.id,
                'view_mode': 'form',
                'target': 'current',
                'context': {'default_picking_type_code': 'internal'}
            }
        else:
            # Multiple pickings - show list view
            title = 'Stock Transfers'
            if self.reverse_picking_id:
                title = 'Original & Reverse Transfers'
            elif self.picking_id.backorder_ids:
                title = 'Stock Transfers & Backorders'

            return {
                'type': 'ir.actions.act_window',
                'name': title,
                'res_model': 'stock.picking',
                'domain': [('id', 'in', pickings.ids)],
                'view_mode': 'list,form',
                'target': 'current',
                'context': {
                    'default_picking_type_code': 'internal',
                    'search_default_group_by_state': 1,
                }
            }

    def action_view_pending_backorders(self):
        """View only the pending backorders (not completed transfers)"""
        if not self.picking_id:
            raise UserError("No stock transfer found for this milk transfer.")

        # Get all related pickings
        all_pickings = self.picking_id
        if self.picking_id.backorder_ids:
            all_pickings |= self.picking_id.backorder_ids

        # If this picking is itself a backorder, get the original and all backorders
        if self.picking_id.backorder_id:
            original_picking = self.picking_id.backorder_id
            all_backorders = original_picking.backorder_ids
            all_pickings = original_picking | all_backorders

        # Filter to show only pending backorders (not done or cancelled)
        pending_pickings = all_pickings.filtered(lambda p: p.state not in ['done', 'cancel'])

        if not pending_pickings:
            raise UserError("No pending backorders found.")

        if len(pending_pickings) == 1:
            # Single pending picking - show form view
            return {
                'type': 'ir.actions.act_window',
                'name': 'Pending Backorder',
                'res_model': 'stock.picking',
                'res_id': pending_pickings.id,
                'view_mode': 'form',
                'target': 'current',
                'context': {'default_picking_type_code': 'internal'}
            }
        else:
            # Multiple pending pickings - show list view
            return {
                'type': 'ir.actions.act_window',
                'name': 'Pending Backorders',
                'res_model': 'stock.picking',
                'domain': [('id', 'in', pending_pickings.ids)],
                'view_mode': 'list,form',
                'target': 'current',
                'context': {
                    'default_picking_type_code': 'internal',
                    'search_default_group_by_state': 1,
                }
            }

    def _calculate_transfer_unit_price(self, fat_percent, clr, chilling_center):
        """Calculate unit price per liter for a specific transfer based on:
        - Price from chilling center's price chart (matching fat%)
        - Bonus amount from chilling center
        - Commission and carrying cost from chilling center (farmer_bill fields)

        Returns: dict with breakdown of price components
        """
        result = {
            'base_price': 0.0,
            'bonus': 0.0,
            'commission': 0.0,
            'carrying_cost': 0.0,
            'addition_1': 0.0,
            'unit_price': 0.0,
        }

        if not chilling_center or not fat_percent:
            return result

        # Get active price chart from chilling center (not factory)
        price_chart = chilling_center.active_price_chart_id
        if not price_chart or not price_chart.line_ids:
            return result

        # Find matching price based on fat and clr
        match = price_chart.line_ids.filtered(
            lambda l: l.fat == fat_percent and l.clr == clr
        )
        if match:
            base_price = match[0].price
        else:
            # Find closest match if exact match not found
            closest = min(
                price_chart.line_ids,
                key=lambda l: abs(l.fat - fat_percent) + abs(l.clr - clr)
            ) if price_chart.line_ids else None
            base_price = closest.price if closest else 0.0

        result['base_price'] = base_price

        # Add bonus amount from chilling center
        result['bonus'] = chilling_center.bonus_amount or 0.0

        # Add commission and carrying cost from chilling center (farmer_bill fields)
        result['commission'] = chilling_center.commission or 0.0
        result['carrying_cost'] = chilling_center.carrying_cost or 0.0

        # Get addition_1 from chilling center company settings
        result['addition_1'] = chilling_center.addition_1 or 0.0

        # Total unit price per liter
        result['unit_price'] = (result['base_price'] + result['bonus'] +
                                result['commission'] + result['carrying_cost'] +
                                result['addition_1'])

        return result

    def action_create_invoice(self):
        """Create invoice directly without wizard"""
        self.ensure_one()
        
        if self.overall_transfer_state != 'done':
            raise UserError("Only completed transfers (Done state) can be invoiced.")
        
        if self.invoice_status == 'invoiced':
            raise UserError("This transfer is already invoiced.")
        
        if self.factory_qty_ltr <= 0:
            raise UserError("Factory quantity must be greater than 0 to create an invoice.")
        
        if not self.fat_factory_percent:
            raise UserError("Fat factory percentage is required to create an invoice.")
        
        # Get default customer (first factory company partner)
        customer = self.env['res.company'].search([('is_factory', '=', True)], limit=1).partner_id
        if not customer:
            raise UserError("No factory company found. Please configure a factory company with partner.")
        
        # Find milk product
        milk_product = self.env['product.product'].sudo().search([('is_milk', '=', True)], limit=1)
        if not milk_product:
            raise UserError("Milk product not found. Please create a milk product with 'is_milk' field set to True.")
        
        chilling_center = self.chilling_center_id
        if not chilling_center or not chilling_center.active_price_chart_id:
            raise UserError(
                "Unable to calculate price. Please ensure the chilling center company has an active price chart configured."
            )
        
        # Calculate unit price with breakdown
        price_breakdown = self._calculate_transfer_unit_price(
            self.fat_factory_percent,
            self.clr_factory,
            chilling_center,
        )
        
        # Prepare invoice line description with breakdown
        description_lines = [f'Milk Delivery - {self.name}']
        description_lines.append('\nTransfer Details:')
        description_lines.append(f'  Date: {self.transfer_date}')
        description_lines.append(f'  Quantity: {self.factory_qty_ltr:.2f} Ltr')
        description_lines.append(f'  Fat: {self.fat_factory_percent:.2f}%')
        
        # Add price component breakdown
        description_lines.append('\nPrice Breakdown (Per Ltr):')
        description_lines.append(f'  Base Price: {price_breakdown["base_price"]:.2f}')
        if price_breakdown['bonus']:
            description_lines.append(f'  Bonus: {price_breakdown["bonus"]:.2f}')
        if price_breakdown['commission']:
            description_lines.append(f'  Commission: {price_breakdown["commission"]:.2f}')
        if price_breakdown['carrying_cost']:
            description_lines.append(f'  Carrying Cost: {price_breakdown["carrying_cost"]:.2f}')
        if price_breakdown['addition_1']:
            description_lines.append(f'  Addition 1: {price_breakdown["addition_1"]:.2f}')
        
        description_lines.append(f'  Unit Price: {price_breakdown["unit_price"]:.2f}')
        total_amount = self.factory_qty_ltr * price_breakdown['unit_price']
        description_lines.append(f'\nTotal Amount: {total_amount:.2f}')
        
        product_description = '\n'.join(description_lines)
        
        # Create invoice
        invoice_vals = {
            'move_type': 'out_invoice',
            'partner_id': customer.id,
            'invoice_date': fields.Date.context_today(self),
            'invoice_origin': self.name,
            'company_id': self.chilling_center_id.id,
            'invoice_line_ids': [(0, 0, {
                'product_id': milk_product.id,
                'name': product_description,
                'quantity': self.factory_qty_ltr,
                'product_uom_id': milk_product.uom_id.id if milk_product.uom_id else False,
                'price_unit': price_breakdown['unit_price'],
            })],
        }
        
        invoice = self.env['account.move'].sudo().create(invoice_vals)
        
        # Link invoice to transfer
        self.write({
            'invoice_ids': [(4, invoice.id)],
            'invoice_status': 'invoiced'
        })
        
        # Return action to view the created invoice
        return {
            'type': 'ir.actions.act_window',
            'name': 'Customer Invoice',
            'res_model': 'account.move',
            'res_id': invoice.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_create_invoice_batch(self):
        """Batch action to create invoices for multiple transfers"""
        # Validate all transfers
        not_done = self.filtered(lambda t: t.overall_transfer_state != 'done')
        if not_done:
            raise UserError(f'Only completed transfers (Done state) can be invoiced. Please check: {", ".join(not_done.mapped("name"))}')
        
        already_invoiced = self.filtered(lambda t: t.invoice_status == 'invoiced')
        if already_invoiced:
            raise UserError(f'Some transfers are already invoiced: {", ".join(already_invoiced.mapped("name"))}')
        
        # Get default customer
        customer = self.env['res.company'].search([('is_factory', '=', True)], limit=1).partner_id
        if not customer:
            raise UserError("No factory company found. Please configure a factory company with partner.")
        
        # Find milk product
        milk_product = self.env['product.product'].sudo().search([('is_milk', '=', True)], limit=1)
        if not milk_product:
            raise UserError("Milk product not found. Please create a milk product with 'is_milk' field set to True.")
        
        created_invoices = self.env['account.move']
        
        # Create separate invoice for each transfer
        for transfer in self:
            if transfer.factory_qty_ltr <= 0:
                raise UserError(f"Factory quantity must be greater than 0 for transfer {transfer.name}.")
            
            if not transfer.fat_factory_percent:
                raise UserError(f"Fat factory percentage is required for transfer {transfer.name}.")
            
            chilling_center = transfer.chilling_center_id
            if not chilling_center or not chilling_center.active_price_chart_id:
                raise UserError(
                    f"Unable to calculate price for transfer {transfer.name}. Please ensure the chilling center company has an active price chart configured."
                )
            
            # Calculate unit price with breakdown
            price_breakdown = transfer._calculate_transfer_unit_price(
                transfer.fat_factory_percent,
                transfer.clr_factory,
                chilling_center,
            )
            
            # Prepare invoice line description with breakdown
            description_lines = [f'Milk Delivery - {transfer.name}']
            description_lines.append('\nTransfer Details:')
            description_lines.append(f'  Date: {transfer.transfer_date}')
            description_lines.append(f'  Quantity: {transfer.factory_qty_ltr:.2f} Ltr')
            description_lines.append(f'  Fat: {transfer.fat_factory_percent:.2f}%')
            
            # Add price component breakdown
            description_lines.append('\nPrice Breakdown (Per Ltr):')
            description_lines.append(f'  Base Price: {price_breakdown["base_price"]:.2f}')
            if price_breakdown['bonus']:
                description_lines.append(f'  Bonus: {price_breakdown["bonus"]:.2f}')
            if price_breakdown['commission']:
                description_lines.append(f'  Commission: {price_breakdown["commission"]:.2f}')
            if price_breakdown['carrying_cost']:
                description_lines.append(f'  Carrying Cost: {price_breakdown["carrying_cost"]:.2f}')
            if price_breakdown['addition_1']:
                description_lines.append(f'  Addition 1: {price_breakdown["addition_1"]:.2f}')
            
            description_lines.append(f'  Unit Price: {price_breakdown["unit_price"]:.2f}')
            total_amount = transfer.factory_qty_ltr * price_breakdown['unit_price']
            description_lines.append(f'\nTotal Amount: {total_amount:.2f}')
            
            product_description = '\n'.join(description_lines)
            
            # Create invoice
            invoice_vals = {
                'move_type': 'out_invoice',
                'partner_id': customer.id,
                'invoice_date': fields.Date.context_today(self),
                'invoice_origin': transfer.name,
                'invoice_line_ids': [(0, 0, {
                    'product_id': milk_product.id,
                    'name': product_description,
                    'quantity': transfer.factory_qty_ltr,
                    'product_uom_id': milk_product.uom_id.id if milk_product.uom_id else False,
                    'price_unit': price_breakdown['unit_price'],
                })],
            }
            
            invoice = self.env['account.move'].sudo().create(invoice_vals)
            created_invoices |= invoice
            
            # Link invoice to transfer
            transfer.write({
                'invoice_ids': [(4, invoice.id)],
                'invoice_status': 'invoiced'
            })
        
        # Return action to view the created invoices
        if len(created_invoices) == 1:
            return {
                'type': 'ir.actions.act_window',
                'name': 'Customer Invoice',
                'res_model': 'account.move',
                'res_id': created_invoices.id,
                'view_mode': 'form',
                'target': 'current',
            }
        else:
            return {
                'type': 'ir.actions.act_window',
                'name': 'Customer Invoices',
                'res_model': 'account.move',
                'view_mode': 'list,form',
                'domain': [('id', 'in', created_invoices.ids)],
                'target': 'current',
                'context': {'create': False},
            }

    def action_view_invoices(self):
        """View related invoices"""
        self.ensure_one()
        
        if not self.invoice_ids:
            raise UserError("No invoices found for this milk transfer.")
        
        if len(self.invoice_ids) == 1:
            # Single invoice - show form view
            return {
                'type': 'ir.actions.act_window',
                'name': 'Customer Invoice',
                'res_model': 'account.move',
                'res_id': self.invoice_ids.id,
                'view_mode': 'form',
                'target': 'current',
            }
        else:
            # Multiple invoices - show list view
            return {
                'type': 'ir.actions.act_window',
                'name': 'Customer Invoices',
                'res_model': 'account.move',
                'domain': [('id', 'in', self.invoice_ids.ids)],
                'view_mode': 'list,form',
                'target': 'current',
            }

    region_id = fields.Many2one(
        'region.region',
        string="Region",
        related='chilling_center_id.region_id',
        store=True,
    )
    area_id = fields.Many2one(
        'area.area',
        string="Area",
        related='chilling_center_id.area_id',
        store=True,
    )
    chilling_center_id = fields.Many2one(
        'res.company',
        string="Chilling Center",
        required=True,
        default=lambda self: self.env.company,
        domain="[('id', 'in', allowed_company_ids)]"
    )

    warehouse_id = fields.Many2one('stock.warehouse', string="Source Warehouse",
                                   domain="[('company_id', '=', chilling_center_id)]", readonly=False,
                                   compute='_get_default_warehouse', store=True)

    default_location_id = fields.Many2one(
        'stock.location',
        string="Source Location",
        domain="[('warehouse_id', '=', warehouse_id), ('usage', '=', 'internal')]",
        compute='_compute_default_location',
        store=True,
        readonly=False
    )

    @api.onchange('region_id')
    def _onchange_region_id(self):
        """Reset area, chilling_center, warehouse, and location when region changes"""
        if self.region_id:
            # Reset area if it doesn't belong to the new region
            if self.area_id and self.area_id.region_id != self.region_id:
                self.area_id = False
                self.chilling_center_id = False
                self.warehouse_id = False
                self.default_location_id = False
        else:
            self.area_id = False
            self.chilling_center_id = False
            self.warehouse_id = False
            self.default_location_id = False

    @api.onchange('area_id')
    def _onchange_area_id(self):
        """Reset chilling_center, warehouse, and location when area changes"""
        if self.area_id:
            # Reset chilling_center if it doesn't belong to the new area
            if self.chilling_center_id and self.chilling_center_id.area_id != self.area_id:
                self.chilling_center_id = False
                self.warehouse_id = False
                self.default_location_id = False
        else:
            self.chilling_center_id = False
            self.warehouse_id = False
            self.default_location_id = False

    @api.onchange('chilling_center_id')
    def _onchange_chilling_center_id(self):
        """Reset warehouse and location when chilling_center changes"""
        if self.chilling_center_id:
            # Reset warehouse if it doesn't belong to the new chilling_center
            if self.warehouse_id and self.warehouse_id.company_id != self.chilling_center_id:
                self.warehouse_id = False
                self.default_location_id = False
        else:
            self.warehouse_id = False
            self.default_location_id = False

    @api.onchange('warehouse_id')
    def _onchange_warehouse_id(self):
        """Reset location when warehouse changes"""
        if self.warehouse_id:
            # Reset location if it doesn't belong to the new warehouse
            if self.default_location_id and self.default_location_id.warehouse_id != self.warehouse_id:
                self.default_location_id = False
        else:
            self.default_location_id = False
    @api.depends('chilling_center_id')
    def _get_default_warehouse(self):
        """Get default warehouse for the current company"""
        for record in self:
            warehouse = self.env['stock.warehouse'].search([
                ('company_id', '=', record.chilling_center_id.id)
            ], limit=1)
            if not warehouse:
                # Fallback to any warehouse if none found for selected company
                warehouse = self.env['stock.warehouse'].search([], limit=1)
            record.warehouse_id = warehouse

    @api.depends('warehouse_id')
    def _compute_default_location(self):
        """Compute the default location (lot_stock_id) from the selected warehouse"""
        for record in self:
            if record.warehouse_id:
                record.default_location_id = record.warehouse_id.lot_stock_id
            else:
                record.default_location_id = False

    tanker_requisition_id = fields.Many2one('milk.tanker.requisition', string="Tanker Requisition")
    requisition_qty = fields.Float(string="Requisition Qty")
    requisition_uom_id = fields.Many2one('uom.uom', string="Requisition UoM")
    # tanker_id = fields.Many2one('fleet.vehicle', string="Tanker", required=True)
    # driver_id = fields.Many2one('res.partner', string="Driver", required=True)
    tanker_in_time = fields.Datetime(string="Tanker In Time", required=True)
    tanker_out_time = fields.Datetime(string="Dispatch Time")
    tanker_load_time = fields.Float(string="Tanker Load Time (Hr)", compute='_compute_tanker_load_time', store=True)

    @api.constrains('tanker_out_time')
    def _check_tanker_out_time(self):
        for record in self:
            if record.tanker_out_time and record.tanker_in_time:
                if record.tanker_out_time < record.tanker_in_time:
                    raise UserError("Dispatch Time cannot be before Tanker In Time.")

    @api.depends('tanker_in_time', 'tanker_out_time')
    def _compute_tanker_load_time(self):
        for record in self:
            if record.tanker_in_time and record.tanker_out_time:
                delta = record.tanker_out_time - record.tanker_in_time
                record.tanker_load_time = delta.total_seconds() / 3600.0
            else:
                record.tanker_load_time = 0.0

    loading_temperature_c = fields.Float(string="Loading Temperature (°C)")

    # QC parameters
    alc_cob_chilling = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative'),
    ], string="Alc/Cob Chilling")

    alc_cob_factory = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative'),
    ], string="Alc/Cob Factory")

    clr_chilling = fields.Float(string="CLR Chilling")
    clr_factory = fields.Float(string="CLR Factory")

    factory_receiving_time = fields.Datetime(string="Factory Receiving Time")
    factory_receiving_temp_c = fields.Float(string="Factory Receiving Temperature (°C)")

    acidity_chilling = fields.Float(string="Acidity Chilling")
    acidity_factory = fields.Float(string="Acidity Factory")

    fat_chilling_percent = fields.Float(string="Fat Chilling (%)")
    fat_chilling = fields.Float(string="Fat Chilling", compute='_compute_fat_chilling', store=True)
    fat_factory_percent = fields.Float(string="Fat Factory (%)")
    fat_factory = fields.Float(string="Fat Factory", compute='_compute_fat_factory', store=True)

    snf_chilling_percent = fields.Float(string="SNF Chilling (%)", compute='_compute_snf_chilling_percent', store=True)
    snf_chilling = fields.Float(string="SNF Chilling", compute='_compute_snf_chilling', store=True)
    snf_factory_percent = fields.Float(string="SNF Factory (%)", compute='_compute_snf_factory_percent', store=True)
    snf_factory = fields.Float(string="SNF Factory", compute='_compute_snf_factory', store=True)

    @api.depends('chilling_center_qty_kg', 'fat_chilling_percent')
    def _compute_fat_chilling(self):
        """Calculate fat_chilling using the formula: fat_chilling = (chilling_center_qty_kg * fat_chilling_percent) / 100"""
        for record in self:
            if record.chilling_center_qty_kg and record.fat_chilling_percent:
                record.fat_chilling = (record.chilling_center_qty_kg * record.fat_chilling_percent) / 100
            else:
                record.fat_chilling = 0.0

    @api.depends('factory_qty_kg', 'fat_factory_percent')
    def _compute_fat_factory(self):
        """Calculate fat_factory using the formula: fat_factory = (factory_qty_kg * fat_factory_percent) / 100"""
        for record in self:
            if record.factory_qty_kg and record.fat_factory_percent:
                record.fat_factory = (record.factory_qty_kg * record.fat_factory_percent) / 100
            else:
                record.fat_factory = 0.0

    @api.depends('chilling_center_qty_kg', 'snf_chilling_percent')
    def _compute_snf_chilling(self):
        """Calculate snf_chilling using the formula: snf_chilling = (chilling_center_qty_kg * snf_chilling_percent) / 100"""
        for record in self:
            if record.chilling_center_qty_kg and record.snf_chilling_percent:
                record.snf_chilling = (record.chilling_center_qty_kg * record.snf_chilling_percent) / 100
            else:
                record.snf_chilling = 0.0

    @api.depends('factory_qty_kg', 'snf_factory_percent')
    def _compute_snf_factory(self):
        """Calculate snf_factory using the formula: snf_factory = (factory_qty_kg * snf_factory_percent) / 100"""
        for record in self:
            if record.factory_qty_kg and record.snf_factory_percent:
                record.snf_factory = (record.factory_qty_kg * record.snf_factory_percent) / 100
            else:
                record.snf_factory = 0.0

    @api.depends('fat_chilling_percent', 'clr_chilling')
    def _compute_snf_chilling_percent(self):
        """Calculate SNF chilling percentage using the formula: snf = (fat / 5.0) + (clr / 4.0) + 0.14"""
        for record in self:
            if record.fat_chilling_percent and record.clr_chilling:
                record.snf_chilling_percent = (record.fat_chilling_percent / 5.0) + (record.clr_chilling / 4.0) + 0.14
            else:
                record.snf_chilling_percent = 0.0

    @api.depends('fat_factory_percent', 'clr_factory')
    def _compute_snf_factory_percent(self):
        """Calculate SNF factory percentage using the formula: snf = (fat / 5.0) + (clr / 4.0) + 0.14"""
        for record in self:
            if record.fat_factory_percent and record.clr_factory:
                record.snf_factory_percent = (record.fat_factory_percent / 5.0) + (record.clr_factory / 4.0) + 0.14
            else:
                record.snf_factory_percent = 0.0

    transfer_date = fields.Date(string="Date", required=True, default=fields.Date.context_today)

    chilling_center_qty_ltr = fields.Float(
        string="Chilling Center Qty (ltr)",
        compute='_compute_chilling_center_qty_ltr',
        store=True
    )

    @api.depends('chamber_fc_quantity_ltr', 'chamber_mc_quantity_ltr', 'chamber_rc_quantity_ltr', 'requisition_qty')
    def _compute_chilling_center_qty_ltr(self):
        for record in self:
            total = (
                (record.chamber_fc_quantity_ltr or 0.0)
                + (record.chamber_mc_quantity_ltr or 0.0)
                + (record.chamber_rc_quantity_ltr or 0.0)
            )
            # if record.requisition_qty and total > record.requisition_qty:
            #     raise UserError(f"Chilling Center Qty ({total}L) cannot be greater than Requisition Qty ({record.requisition_qty}L).")
            record.chilling_center_qty_ltr = total
    # todo:  will be enabled if chilling_center_qty_ltr will be readable
    # @api.constrains('chilling_center_qty_ltr', 'chamber_fc_quantity_ltr', 'chamber_mc_quantity_ltr', 'chamber_rc_quantity_ltr')
    # def _check_chilling_center_qty_ltr(self):
    #     for record in self:
    #         chamber_sum = (
    #             (record.chamber_fc_quantity_ltr or 0.0)
    #             + (record.chamber_mc_quantity_ltr or 0.0)
    #             + (record.chamber_rc_quantity_ltr or 0.0)
    #         )
    #         if record.chilling_center_qty_ltr and abs(record.chilling_center_qty_ltr - chamber_sum) > 0.01:
    #             raise UserError("Chilling Center Qty (ltr) must be equal to the sum of Chamber FC, MC, and RC quantities.")
    chilling_center_qty_kg = fields.Float(string="Chilling Center Qty (Kg)", compute='_compute_chilling_center_qty_kg',
                                          store=True)

    @api.depends('chilling_center_qty_ltr', 'clr_chilling')
    def _compute_chilling_center_qty_kg(self):
        """Compute kg from liters using CLR-based formula: ltr_qty * ((clr/1000) + 1)"""
        for record in self:
            if record.chilling_center_qty_ltr and record.clr_chilling:
                record.chilling_center_qty_kg = record.chilling_center_qty_ltr * ((record.clr_chilling / 1000) + 1)
            else:
                record.chilling_center_qty_kg = 0.0

    factory_qty_ltr = fields.Float(string="Factory Qty (ltr)")
    factory_qty_kg = fields.Float(string="Factory Qty (Kg)")
    #
    # @api.depends('factory_qty_ltr', 'chilling_center_id.litre_to_kg_factor')
    # def _compute_factory_qty_kg(self):
    #     """Compute kg from liters using company's conversion factor"""
    #     for record in self:
    #         if record.factory_qty_ltr and record.chilling_center_id:
    #             factor = record.chilling_center_id.litre_to_kg_factor or 1.027
    #             record.factory_qty_kg = record.factory_qty_ltr * factor
    #         else:
    #             record.factory_qty_kg = 0.0

    # Milk Receiving Information
    milk_receiving_date = fields.Date(string="Milk Receive on Date", default=fields.Date.context_today)
    morning_shift_qty_ltr = fields.Float(string="Morning Shift Qty (ltr)")
    evening_shift_qty_ltr = fields.Float(string="Evening Shift Qty (ltr)")

    previous_stock_kg = fields.Float(
        string="Previous Stock (Kg)",
        compute='_compute_previous_stock',
        store=True,
        readonly=True,
        help="Stock in Kg before transfer. Updates until transfer is done, then freezes."
    )
    previous_stock_ltr = fields.Float(
        string="Previous Stock (ltr)",
        compute='_compute_previous_stock',
        store=True,
        readonly=True,
        help="Stock in litres before transfer. Updates until transfer is done, then freezes."
    )

    @api.depends('default_location_id', 'clr_chilling', 'overall_transfer_state')
    def _compute_previous_stock(self):
        """
        Compute previous stock from location quants.
        - Updates dynamically while transfer is not done (allows for stock additions)
        - Freezes when transfer state becomes 'done'
        """
        milk_product = self.env['product.product'].sudo().search([('is_milk', '=', True)], limit=1)

        for record in self:
            # If transfer is done, DON'T recompute - keep stored values
            if record.overall_transfer_state == 'done':
                continue

            # For draft/in-progress transfers, compute current stock
            if not milk_product or not record.default_location_id:
                record.previous_stock_kg = 0.0
                record.previous_stock_ltr = 0.0
                continue

            # Get current stock quantity from quants (in litres)
            quants = self.env['stock.quant'].sudo().search([
                ('product_id', '=', milk_product.id),
                ('location_id', 'child_of', record.default_location_id.id)
            ])
            qty_ltr = sum(quants.mapped('quantity')) or 0.0
            record.previous_stock_ltr = qty_ltr

            # Convert ltr -> kg using CLR-based formula
            clr = record.clr_chilling or 0
            record.previous_stock_kg = qty_ltr * ((clr / 1000) + 1) if clr else qty_ltr

    total_available_qty_ltr = fields.Float(string="Total Available Qty (ltr)",
                                           compute='_compute_total_available_qty_ltr')

    closing_stock_ltr = fields.Float(string="Closing Stock (ltr)")

    # Tanker Loading Status
    @api.depends('chilling_center_qty_ltr')
    def _compute_total_available_qty_ltr(self):
        for record in self:
            record.total_available_qty_ltr = record.chilling_center_qty_ltr

    # Tanker Loading Status
    chamber_fc_quantity_ltr = fields.Float(string="Chamber FC Quantity (ltr)")

    chamber_mc_quantity_ltr = fields.Float(string="Chamber MC Quantity (ltr)")

    chamber_rc_quantity_ltr = fields.Float(string="Chamber RC Quantity (ltr)")

    # Chamber Lock Number Information

    # chamber_fc_received_lock_no = fields.Char(string="Chamber FC Lock No", compute='_compute_chamber_lock_no'
    #                                          )
    # chamber_mc_received_lock_no = fields.Char(string="Chamber MC Lock No", compute='_compute_chamber_lock_no'
    #                                           )
    # chamber_rc_received_lock_no = fields.Char(string="Chamber RC Lock No", compute='_compute_chamber_lock_no'
    #                                           )

    # todo:  will be enabled later if needed
    # chamber_fc_quantity_kg = fields.Float(string="Chamber FC Quantity (Kg)", compute='_compute_chamber_quantities_kg',
    #                                       store=True)
    # chamber_mc_quantity_kg = fields.Float(string="Chamber MC Quantity (Kg)", compute='_compute_chamber_quantities_kg',
    #                                       store=True)
    # chamber_rc_quantity_kg = fields.Float(string="Chamber RC Quantity (Kg)", compute='_compute_chamber_quantities_kg',
    #                                       store=True)

    # def _compute_chamber_lock_no(self):
    #     for record in self:
    #         if record.tanker_id:
    #             record.chamber_fc_received_lock_no = record.tanker_id.chamber_fc_lock_no
    #             record.chamber_mc_received_lock_no = record.tanker_id.chamber_mc_lock_no
    #             record.chamber_rc_received_lock_no = record.tanker_id.chamber_rc_lock_no
    # def _compute_chamber_lock_no(self):
    #     for record in self:
    #         if record.tanker_id:
    #             record.chamber_fc_received_lock_no = record.tanker_id.chamber_fc_lock_no
    #             record.chamber_mc_received_lock_no = record.tanker_id.chamber_mc_lock_no
    #             record.chamber_rc_received_lock_no = record.tanker_id.chamber_rc_lock_no

    chamber_fc_sended_lock_no = fields.Char(string="Chamber FC Sent Lock No")
    chamber_mc_sended_lock_no = fields.Char(string="Chamber MC Sent Lock No")
    chamber_rc_sended_lock_no = fields.Char(string="Chamber RC Sent Lock No")
    chamber_outlet_sended_lock_no = fields.Char(string="Chamber Outlet Sent Lock No")

    # todo:  will be enabled later if needed
    # @api.depends('chamber_fc_quantity_ltr', 'chamber_mc_quantity_ltr', 'chamber_rc_quantity_ltr',
    #              'chilling_center_id.litre_to_kg_factor')
    # def _compute_chamber_quantities_kg(self):
    #     """Compute kg from liters for all chamber quantities using company's conversion factor"""
    #     for record in self:
    #         factor = record.chilling_center_id.litre_to_kg_factor or 1.027 if record.chilling_center_id else 1.027
    #
    #         record.chamber_fc_quantity_kg = (record.chamber_fc_quantity_ltr or 0.0) * factor
    #         record.chamber_mc_quantity_kg = (record.chamber_mc_quantity_ltr or 0.0) * factor
    #         record.chamber_rc_quantity_kg = (record.chamber_rc_quantity_ltr or 0.0) * factor

    # @api.depends('chamber_fc_sended_lock_no', 'chamber_mc_sended_lock_no', 'chamber_rc_sended_lock_no')
    # def _update_chamber_lock_no(self):
    #     for record in self:
    #         if record.tanker_id:
    #             # batch the changes into a single write call
    #             record.tanker_id.write({
    #                 'chamber_fc_lock_no': record.chamber_fc_sended_lock_no,
    #                 'chamber_mc_lock_no': record.chamber_mc_sended_lock_no,
    #                 'chamber_rc_lock_no': record.chamber_rc_sended_lock_no,
    #             })
    # @api.depends('chamber_fc_sended_lock_no', 'chamber_mc_sended_lock_no', 'chamber_rc_sended_lock_no')
    # def _update_chamber_lock_no(self):
    #     for record in self:
    #         if record.tanker_id:
    #             # batch the changes into a single write call
    #             record.tanker_id.write({
    #                 'chamber_fc_lock_no': record.chamber_fc_sended_lock_no,
    #                 'chamber_mc_lock_no': record.chamber_mc_sended_lock_no,
    #                 'chamber_rc_lock_no': record.chamber_rc_sended_lock_no,
    #             })

    remarks = fields.Text(string="Remarks")

    def action_cancel_stock_transfer(self):
        """Cancel/Reverse the stock transfer by creating a return picking"""
        returned_pickings = self.env['stock.picking']
        for record in self:
            if not record.picking_id:
                raise UserError("No stock transfer found to cancel for this milk transfer.")

            if record.picking_id.state not in ['done']:
                raise UserError("Can only cancel completed stock transfers.")

            if record.overall_transfer_state == 'cancel':
                raise UserError("This stock transfer has already been cancelled.")

            # Create return wizard for this picking
            return_wizard = self.env['stock.return.picking'].create({
                'picking_id': record.picking_id.id,
            })

            # Process the return to create the return picking
            return_action = return_wizard.action_create_returns_all()

            # Resolve the created return picking
            return_picking = None
            if return_action and return_action.get('res_id'):
                return_picking = self.env['stock.picking'].browse(return_action['res_id'])
            else:
                # Fallback: find the return picking by origin
                return_picking = self.env['stock.picking'].search([
                    ('origin', '=', f'Return of {record.picking_id.name}')
                ], limit=1)
                if not return_picking:
                    raise UserError("Failed to create return picking.")

            # Try to confirm/assign/validate the return picking
            if return_picking.state in ['draft', 'waiting', 'confirmed']:
                try:
                    return_picking.action_confirm()
                except Exception:
                    # some workflows might not need confirm; continue
                    pass
            # Ensure assignment if possible
            try:
                if return_picking.state in ['confirmed', 'waiting']:
                    return_picking.action_assign()
            except Exception:
                pass
            # Validate if assigned
            if return_picking.state == 'assigned':
                try:
                    return_picking.button_validate()
                except Exception:
                    pass

            # Link and update states for this record
            record.reverse_picking_id = return_picking
            record.overall_transfer_state = 'cancel'
            record.closing_stock_ltr = record.previous_stock_ltr

            if record.tanker_requisition_id:
                record.tanker_requisition_id.write({
                    'state': 'approved',
                    'has_milk_transfers': False,
                })

            returned_pickings |= return_picking

        # Prepare the return action for the user
        if not returned_pickings:
            raise UserError("No return pickings were created.")

        if len(returned_pickings) == 1:
            return {
                'type': 'ir.actions.act_window',
                'name': 'Return Transfer',
                'res_model': 'stock.picking',
                'res_id': returned_pickings.id,
                'view_mode': 'form',
                'target': 'current',
            }
        else:
            return {
                'type': 'ir.actions.act_window',
                'name': 'Return Transfers',
                'res_model': 'stock.picking',
                'domain': [('id', 'in', returned_pickings.ids)],
                'view_mode': 'list,form',
                'target': 'current',
            }
