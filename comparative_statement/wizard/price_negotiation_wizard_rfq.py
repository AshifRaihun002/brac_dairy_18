from typing import Dict, List

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PriceNegotiationRFQ(models.TransientModel):
    _name = 'price.negotiation.rfq'
    _description = "RFQ Price Negotiation"

    rfq_id = fields.Many2one('request.for.quotation', string='RFQ', required=True)
    purchase_process = fields.Selection(
        [
            ('local_purchase', 'Local'),
            ('foreign_purchase', 'Foreign')
        ], string='Currency Type', default='local_purchase', required=True
    )
    negotiation_line_ids = fields.One2many(
        'price.negotiation.rfq.line', 'negotiation_id',
        string='Negotiation Lines'
    )

    @api.model
    def default_get(self, fields_list):
        res = super(PriceNegotiationRFQ, self).default_get(fields_list)
        context = self._context or {}

        if context.get('default_rfq_id'):
            rfq_id = context.get('default_rfq_id')
            purchase_process = context.get('default_purchase_process')

            negotiable_lines = context.get('negotiable_lines', [])

            # Get RFQ record
            rfq = self.env['request.for.quotation'].browse(rfq_id)

            # Get all negotiable quotation lines
            quotation_lines = self.env['quotation.line'].browse(negotiable_lines)

            # Create negotiation lines grouped by product
            negotiation_lines = []
            for line in quotation_lines:
                if line.cs_quotation_order_ids and line.cs_quotation_order_ids.state == 'cancel':
                    continue
                # Get comparative statement status
                css = self.env['comparative.statement'].search([
                    ('rfq_line_id', '=', line.lot_id.id),
                    ('state', '!=', 'cancel')
                ], limit=1)

                quotation_order = line.cs_quotation_order_ids
                line_purchase_process = quotation_order.purchase_process if quotation_order else purchase_process

                # Calculate foreign prices if applicable
                local_currency = line.local_price_unit_currency_id
                foreign_currency = line.foreign_price_unit_currency_id
                current_foreign_price = line.foreign_price_unit

                negotiation_lines.append((0, 0, {
                    'qo_line_id': line.id,
                    'product_id': line.product_id.id,
                    'quotation_order_id': line.cs_quotation_order_ids.id,
                    'vendor_id': line.cs_quotation_order_ids.vendor_id.id if line.cs_quotation_order_ids.vendor_id else False,
                    'vendor_name': line.cs_quotation_order_ids.vendor_id.name if line.cs_quotation_order_ids.vendor_id else '',
                    'quotation_order_name': line.cs_quotation_order_ids.name,
                    'current_price': line.price_unit,
                    'purchase_process': line_purchase_process,  # Each line shows its specific purchase process
                    'new_price': line.price_unit,  # Default to current price
                    'product_qty': line.product_qty,
                    'approve_qty': line.approve_qty,
                    'unit_of_measure': line.unit_of_measure.id,
                    'specification': line.specification or line.vendor_specification or '',
                    'vendor_specification': line.vendor_specification or '',
                    'cs_status': css.state if css else 'draft',
                    'is_addition_cost': line.is_addition_cost,
                    'remark': line.remark or '',
                    'local_currency_id': local_currency.id,
                    'foreign_currency_id': foreign_currency.id,
                    'current_foreign_price': current_foreign_price,
                    'new_foreign_price': current_foreign_price,
                    'vat_and_ait': line.vat_and_ait,
                    'status': line.status,
                    'is_award': line.is_award,
                    'total_po_qty': line.total_po_qty,
                }))

            res['rfq_id'] = rfq_id
            res['negotiation_line_ids'] = negotiation_lines

        return res

    def apply_negotiation(self):
        """Apply price changes and create price history"""
        updated_lines = 0
        errors = []
        # Process each valid line
        for wizard_line in self.negotiation_line_ids:
            qo_line = wizard_line.qo_line_id

            # Check if the quotation line still exists
            if not qo_line.exists():
                errors.append(
                    _("Quotation line no longer exists for product: %s") % getattr(wizard_line.product_id, 'name',
                                                                                   'Unknown'))
                continue

            # Check if line has comparative statement in 'done' state
            css = self.env['comparative.statement'].search([
                ('rfq_line_id', '=', qo_line.lot_id.id if qo_line.lot_id else False),
                ('state', '!=', 'cancel')
            ])

            if any(cs.state == 'done' for cs in css) and not qo_line.is_addition_cost:
                errors.append(
                    _("Cannot negotiate product '%s' - comparative statement is already approved.") % qo_line.product_id.name)
                continue

            vals = {}

            purchase_process = qo_line.cs_quotation_order_ids.purchase_process

            if purchase_process == 'foreign_purchase':
                vals['foreign_price_unit'] = wizard_line.new_foreign_price
            else:
                vals['price_unit'] = wizard_line.new_price

            qo_line.write(vals)
            # Create price history record for price changes
            if wizard_line.new_price == qo_line.price_unit:
                self.env['price.history'].sudo().create({
                    'qo_id': qo_line.cs_quotation_order_ids.id,
                    'qo_line_id': qo_line.id,
                    'user': self.env.user.id,
                    'purchase_process':wizard_line.purchase_process,
                    'old_price': wizard_line.current_price,
                    'new_price': wizard_line.new_price,
                    'old_foreign_price': wizard_line.current_foreign_price,
                    'new_foreign_price': wizard_line.new_foreign_price,
                    'comment': wizard_line.remark or _("Price negotiated from RFQ level"),
                })


class PriceNegotiationRFQLine(models.TransientModel):
    _name = 'price.negotiation.rfq.line'
    _description = "RFQ Price Negotiation Line"

    negotiation_id = fields.Many2one('price.negotiation.rfq', string='Negotiation')
    qo_line_id = fields.Many2one(
        'quotation.line',
        string='Quotation Line',
        required=False, store=True
    )
    product_id = fields.Many2one('product.product', string='Product')
    quotation_order_id = fields.Many2one('quotation.order', string='Quotation Order', )
    vendor_id = fields.Many2one('res.partner', string='Vendor', )
    vendor_name = fields.Char(string='Vendor Name', related='vendor_id.name')
    quotation_order_name = fields.Char(string='Quotation Reference')

    # Price fields
    current_price = fields.Float(string='Current Unit Price')
    new_price = fields.Float(string='New Unit Price', required=True)
    current_foreign_price = fields.Float(string='Current Foreign Price')
    new_foreign_price = fields.Float(string='New Foreign Price')

    # Quantity fields
    product_qty = fields.Float(string='Quantity', )
    approve_qty = fields.Float(string='Approved Quantity')
    unit_of_measure = fields.Many2one('uom.uom', string='Unit of Measure')
    total_po_qty = fields.Float(string='Total PO Quantity', readonly=True)

    # Specification fields
    specification = fields.Text(string='Specification', readonly=True)
    vendor_specification = fields.Text(string='Vendor Specification')
    purchase_process = fields.Selection(
        [
            ('local_purchase', 'Local'),
            ('foreign_purchase', 'Foreign')
        ], string='Currency Type', default='local_purchase', required=True
    )

    # Status fields
    cs_status = fields.Selection([
        ('draft', 'Draft'),
        ('approval_pending', 'Approval Pending'),
        ('done', 'Approved'),
        ('cancel', 'Rejected'),
        ('not_available', 'Not Available')
    ], string='CS Status', readonly=True)

    status = fields.Selection([
        ('responsive', 'Responsive'),
        ('non_responsive', 'Non-Responsive')
    ], string='Status', readonly=True)

    # Additional fields
    is_addition_cost = fields.Boolean(string='Is Addition Service', readonly=True)
    is_award = fields.Boolean(string='Awarded', readonly=True)
    vat_and_ait = fields.Selection([
        ('including_vat_tax', 'Including VAT and Tax'),
        ('excluding_vat_tax', 'Excluding VAT and Tax'),
        ('vat_exclude_tax_include', 'VAT Exclude Tax Included'),
        ('vat_exempted_tax_include', 'VAT Exempted Tax Included'),
        ('vat_include_tax_exempted', 'VAT Included Tax Exempted')
    ], string='VAT & TAX', readonly=True)

    # Currency fields
    local_currency_id = fields.Many2one('res.currency', string='Local Currency', readonly=True)
    foreign_currency_id = fields.Many2one('res.currency', string='Foreign Currency', readonly=True)

    # Remarks
    remark = fields.Text(string="Remark")

    # Computed fields
    price_difference = fields.Float(string='Price Difference', compute='_compute_price_difference', readonly=True)
    price_difference_percent = fields.Float(string='Difference %', compute='_compute_price_difference', readonly=True)

    @api.depends('current_price', 'new_price')
    def _compute_price_difference(self):
        for record in self:
            if record.current_price and record.current_price != 0:
                record.price_difference = record.new_price - record.current_price
                record.price_difference_percent = ((
                                                           record.new_price - record.current_price) / record.current_price) * 100
            else:
                record.price_difference = 0.0
                record.price_difference_percent = 0.0

    @api.onchange('new_price')
    def _onchange_new_price(self):
        """Update foreign price when local price changes"""
        for record in self:
            if record.new_price < 0:
                return {
                    'warning': {
                        'title': _('Warning'),
                        'message': _('Price cannot be negative.'),
                    }
                }

            # Auto-calculate foreign price based on currency conversion
            if (record.local_currency_id and record.foreign_currency_id and
                    record.local_currency_id != record.foreign_currency_id):
                try:
                    # This is a simplified conversion - you might want to use actual exchange rates
                    # You can enhance this with actual rate conversion logic
                    record.new_foreign_price = record.new_price  # Placeholder logic
                except Exception:
                    pass

    @api.onchange('new_foreign_price')
    def _onchange_new_foreign_price(self):
        """Update local price when foreign price changes"""
        for record in self:
            if record.new_foreign_price < 0:
                return {
                    'warning': {
                        'title': _('Warning'),
                        'message': _('Foreign price cannot be negative.'),
                    }
                }
