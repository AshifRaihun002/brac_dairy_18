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
        ]
    )
    transfer_ids = fields.Many2many(
        'milk.transfer',
        string='Milk Transfers',
        readonly=True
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
    invoice_date = fields.Date(
        string='Invoice Date',
        default=fields.Date.context_today,
        required=True
    )

    @api.depends('transfer_ids')
    def _compute_totals(self):
        for wizard in self:
            if wizard.transfer_ids:
                wizard.total_quantity_ltr = sum(wizard.transfer_ids.mapped('chilling_center_qty_ltr'))
                wizard.total_quantity_kg = sum(wizard.transfer_ids.mapped('chilling_center_qty_kg'))
            else:
                wizard.total_quantity_ltr = 0.0
                wizard.total_quantity_kg = 0.0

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

    def action_create_invoice(self):
        self.ensure_one()
        
        if not self.transfer_ids:
            raise UserError(_('No milk transfers selected for invoicing.'))
        
        # Find milk product
        milk_product = self.env['product.product'].sudo().search([('is_milk', '=', True)], limit=1)
        if not milk_product:
            raise UserError(_('Milk product not found. Please create a milk product with "is_milk" field set to True.'))
        
        # Determine unit of measure and total quantity
        kg_uom = self.env.ref('uom.product_uom_kgm', raise_if_not_found=False)
        if kg_uom and milk_product.uom_id and milk_product.uom_id.id == kg_uom.id:
            # Product is measured in kg
            total_qty = self.total_quantity_kg
            product_uom = kg_uom.id
        else:
            # Product is measured in litres
            total_qty = self.total_quantity_ltr
            product_uom = milk_product.uom_id.id if milk_product.uom_id else False
        
        # Get price from product
        price_unit = milk_product.lst_price or 0.0
        
        # Create invoice
        invoice_vals = {
            'move_type': 'out_invoice',
            'partner_id': self.customer_id.id,
            'invoice_date': self.invoice_date,
            'invoice_origin': ', '.join(self.transfer_ids.mapped('name')),
            'invoice_line_ids': [(0, 0, {
                'product_id': milk_product.id,
                'name': milk_product.name or 'Milk',
                'quantity': total_qty,
                'product_uom_id': product_uom,
                'price_unit': price_unit,
            })],
        }
        
        invoice = self.env['account.move'].sudo().create(invoice_vals)
        
        # Link invoice to transfers
        for transfer in self.transfer_ids:
            transfer.write({
                'invoice_ids': [(4, invoice.id)],
                'invoice_status': 'invoiced'
            })
        
        # Return action to view the created invoice
        return {
            'type': 'ir.actions.act_window',
            'name': _('Customer Invoice'),
            'res_model': 'account.move',
            'res_id': invoice.id,
            'view_mode': 'form',
            'target': 'current',
        }
