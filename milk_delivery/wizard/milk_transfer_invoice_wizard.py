# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError


class MilkTransferInvoiceWizard(models.TransientModel):
    _name = 'milk.transfer.invoice.wizard'
    _description = 'Milk Transfer Invoice Wizard'

    customer_id = fields.Many2one(
        'res.partner',
        string='Customer',
        required=True,
        domain=lambda self: [
            ('id', 'in', self.env['res.company']
                .search([('is_factory', '=', True)])
                .mapped('partner_id')
                .ids)
        ],
        default=lambda self: self._default_customer_id()
    )
    transfer_ids = fields.Many2many(
        'milk.transfer',
        string='Milk Transfers',
        readonly=True
    )
    wizard_line_ids = fields.One2many(
        'milk.transfer.invoice.wizard.line',
        'wizard_id',
        string='Transfer Lines',
        compute='_compute_wizard_lines',
        store=False
    )
    total_quantity_ltr = fields.Float(
        string='Total Quantity (Ltr)',
        compute='_compute_totals',
        readonly=True
    )
    total_quantity_kg = fields.Float(
        string='Total Quantity (Kg)',
        compute='_compute_totals',
        readonly=True
    )
    unit_price = fields.Float(
        string='Unit Price (Per Ltr)',
        compute='_compute_totals',
        readonly=True
    )
    total_amount = fields.Float(
        string='Total Amount',
        compute='_compute_totals',
        readonly=True
    )
    invoice_date = fields.Date(
        string='Invoice Date',
        default=fields.Date.context_today,
        required=True
    )

    @api.depends('transfer_ids')
    def _compute_wizard_lines(self):
        """Compute wizard lines to show individual transfer pricing"""
        for wizard in self:
            wizard.wizard_line_ids = [(5, 0, 0)]  # Clear existing lines

            if not wizard.transfer_ids:
                continue

            lines = []
            for transfer in wizard.transfer_ids:
                if transfer.factory_qty_ltr > 0 and transfer.fat_factory_percent:
                    # Get chilling center's price chart (not factory's)
                    chilling_center = transfer.chilling_center_id
                    if not chilling_center or not chilling_center.active_price_chart_id:
                        continue

                    # Calculate unit price with breakdown for this specific transfer
                    price_breakdown = wizard._calculate_transfer_unit_price(
                        transfer.fat_factory_percent,
                        transfer.clr_factory,
                        chilling_center,
                        chilling_center
                    )

                    lines.append((0, 0, {
                        'transfer_id': transfer.id,
                        'transfer_name': transfer.name,
                        'transfer_date': transfer.transfer_date,
                        'factory_qty_ltr': transfer.factory_qty_ltr,
                        'fat_factory_percent': transfer.fat_factory_percent,
                        'fat_clr': transfer.clr_factory,
                        'base_price': price_breakdown['base_price'],
                        'bonus': price_breakdown['bonus'],
                        'commission': price_breakdown['commission'],
                        'carrying_cost': price_breakdown['carrying_cost'],
                        'addition_1': price_breakdown['addition_1'],
                        'unit_price': price_breakdown['unit_price'],
                        'subtotal': transfer.factory_qty_ltr * price_breakdown['unit_price'],
                    }))

            wizard.wizard_line_ids = lines

    @api.depends('transfer_ids')
    def _compute_totals(self):
        for wizard in self:
            if wizard.transfer_ids:
                # Use factory quantities instead of chilling center quantities
                total_qty_ltr = sum(wizard.transfer_ids.mapped('factory_qty_ltr'))
                total_qty_kg = sum(wizard.transfer_ids.mapped('factory_qty_kg'))

                wizard.total_quantity_ltr = total_qty_ltr
                wizard.total_quantity_kg = total_qty_kg

                # Calculate average unit price and total amount from wizard lines
                if wizard.wizard_line_ids:
                    total_amount = sum(wizard.wizard_line_ids.mapped('subtotal'))
                    wizard.total_amount = total_amount
                    wizard.unit_price = total_amount / total_qty_ltr if total_qty_ltr > 0 else 0.0
                else:
                    wizard.unit_price = 0.0
                    wizard.total_amount = 0.0
            else:
                wizard.total_quantity_ltr = 0.0
                wizard.total_quantity_kg = 0.0
                wizard.unit_price = 0.0
                wizard.total_amount = 0.0

    def _default_customer_id(self):
        """Get default customer (first factory company partner)"""
        factory_partner = self.env['res.company'].search([('is_factory', '=', True)], limit=1).partner_id
        return factory_partner.id if factory_partner else False

    @api.model
    def default_get(self, fields_list):
        res = super(MilkTransferInvoiceWizard, self).default_get(fields_list)
        active_ids = self.env.context.get('active_ids', [])
        
        if active_ids:
            transfers = self.env['milk.transfer'].browse(active_ids)
            
            # Validate that all transfers are in 'done' state
            not_done = transfers.filtered(lambda t: t.overall_transfer_state != 'done')
            if not_done:
                raise UserError(_('Only completed transfers (Done state) can be invoiced. Please check: %s') % ', '.join(not_done.mapped('name')))
            
            # Validate that none are already fully invoiced
            already_invoiced = transfers.filtered(lambda t: t.invoice_status == 'invoiced')
            if already_invoiced:
                raise UserError(_('Some transfers are already invoiced: %s') % ', '.join(already_invoiced.mapped('name')))
            
            res['transfer_ids'] = [(6, 0, active_ids)]
        
        return res

    def _calculate_transfer_unit_price(self, fat_percent, clr,  chilling_center, chilling_center_dup):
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

        price_chart = chilling_center.active_price_chart_id
        if not price_chart or not price_chart.line_ids:
            return result

        match = price_chart.line_ids.filtered(
            lambda l: l.fat == fat_percent and l.clr == clr
        )
        if match:
            base_price = match[0].price
        else:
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

    def _calculate_unit_price(self):
        """Calculate average unit price per liter based on wizard lines"""
        self.ensure_one()

        if not self.wizard_line_ids or self.total_quantity_ltr == 0:
            return 0.0

        # Calculate from wizard lines
        total_amount = sum(self.wizard_line_ids.mapped('subtotal'))
        return total_amount / self.total_quantity_ltr if self.total_quantity_ltr > 0 else 0.0


    def action_create_invoice(self):
        self.ensure_one()
        
        if not self.transfer_ids:
            raise UserError(_('No milk transfers selected for invoicing.'))
        
        if self.total_quantity_ltr <= 0:
            raise UserError(_('Total factory quantity must be greater than 0 to create an invoice.'))

        # Find milk product
        milk_product = self.env['product.product'].sudo().search([('is_milk', '=', True)], limit=1)
        if not milk_product:
            raise UserError(_('Milk product not found. Please create a milk product with "is_milk" field set to True.'))

        # Create separate invoice for each transfer
        created_invoices = self.env['account.move']

        for wizard_line in self.wizard_line_ids:
            transfer = wizard_line.transfer_id
            chilling_center = transfer.chilling_center_id

            if not chilling_center or not chilling_center.active_price_chart_id:
                raise UserError(_(
                    'Unable to calculate price for transfer %s. Please ensure the chilling center company has an active price chart configured.'
                ) % transfer.name)

            # Prepare invoice line description with breakdown for this transfer
            description_lines = [_('Milk Delivery - %s') % transfer.name]
            description_lines.append(_('\nTransfer Details:'))
            description_lines.append(_('  Date: %s') % transfer.transfer_date)
            description_lines.append(_('  Quantity: %.2f Ltr') % wizard_line.factory_qty_ltr)
            description_lines.append(_('  Fat: %.2f%%') % wizard_line.fat_factory_percent)

            # Add price component breakdown
            description_lines.append(_('\nPrice Breakdown (Per Ltr):'))
            description_lines.append(_('  Base Price: %.2f') % wizard_line.base_price)
            if wizard_line.bonus:
                description_lines.append(_('  Bonus: %.2f') % wizard_line.bonus)
            if wizard_line.commission:
                description_lines.append(_('  Commission: %.2f') % wizard_line.commission)
            if wizard_line.carrying_cost:
                description_lines.append(_('  Carrying Cost: %.2f') % wizard_line.carrying_cost)
            if wizard_line.addition_1:
                description_lines.append(_('  Addition 1: %.2f') % wizard_line.addition_1)

            description_lines.append(_('  Unit Price: %.2f') % wizard_line.unit_price)
            description_lines.append(_('\nTotal Amount: %.2f') % wizard_line.subtotal)

            product_description = '\n'.join(description_lines)

            # Create individual invoice for this transfer
            invoice_vals = {
                'move_type': 'out_invoice',
                'partner_id': self.customer_id.id,
                'invoice_date': self.invoice_date,
                'invoice_origin': transfer.name,
                'invoice_line_ids': [(0, 0, {
                    'product_id': milk_product.id,
                    'name': product_description,
                    'quantity': wizard_line.factory_qty_ltr,
                    'product_uom_id': milk_product.uom_id.id if milk_product.uom_id else False,
                    'price_unit': wizard_line.unit_price,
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
            # Single invoice - show form view
            return {
                'type': 'ir.actions.act_window',
                'name': _('Customer Invoice'),
                'res_model': 'account.move',
                'res_id': created_invoices.id,
                'view_mode': 'form',
                'target': 'current',
            }
        else:
            # Multiple invoices - show list view
            return {
                'type': 'ir.actions.act_window',
                'name': _('Customer Invoices'),
                'res_model': 'account.move',
                'view_mode': 'list,form',
                'domain': [('id', 'in', created_invoices.ids)],
                'target': 'current',
                'context': {'create': False},
            }


class MilkTransferInvoiceWizardLine(models.TransientModel):
    _name = 'milk.transfer.invoice.wizard.line'
    _description = 'Milk Transfer Invoice Wizard Line'

    wizard_id = fields.Many2one('milk.transfer.invoice.wizard', string='Wizard', required=True, ondelete='cascade')
    transfer_id = fields.Many2one('milk.transfer', string='Transfer', readonly=True)
    transfer_name = fields.Char(string='Transfer', readonly=True)
    transfer_date = fields.Date(string='Date', readonly=True)
    factory_qty_ltr = fields.Float(string='Qty (Ltr)', readonly=True)
    fat_factory_percent = fields.Float(string='Fat %', readonly=True)
    fat_clr= fields.Float(string='CLR', readonly=True)

    # Price breakdown fields
    base_price = fields.Float(string='Base Price', readonly=True, help="Price from price chart based on fat%")
    bonus = fields.Float(string='Bonus', readonly=True, help="Bonus amount per liter")
    commission = fields.Float(string='Commission', readonly=True, help="Commission per liter")
    carrying_cost = fields.Float(string='Carrying Cost', readonly=True, help="Carrying cost per liter")
    addition_1 = fields.Float(string='Additional Price (Per Ltr)', readonly=True, help="Additional amount per liter from chilling center settings")

    unit_price = fields.Float(string='Unit Price', readonly=True)
    subtotal = fields.Float(string='Subtotal', readonly=True)

