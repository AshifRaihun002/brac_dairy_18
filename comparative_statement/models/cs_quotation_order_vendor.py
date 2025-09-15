from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class QOVendor(models.Model):
    _name = 'cs.quotation.order.vendor'
    _description = 'Quotation Order Vendor'

    lot_number = fields.Char(string='Lot Number')
    lot_id = fields.Many2one('request.for.quotation.line', string='RFQ LOT', domain="""[('id', 'in', rfq_line_ids)]""")
    rfq_line_ids = fields.Binary(compute='compute_rfq_lines')
    product_id = fields.Many2one('product.product', string='Product')
    specification = fields.Text(string='Specification')
    vendor_specification = fields.Text(string='Vendor Specification')
    product_qty = fields.Float(string='Quantity', digits='Product Unit of Measure')
    approve_qty = fields.Float(string='Approved Quantity', digits='Product Unit of Measure')
    unit_of_measure = fields.Many2one('uom.uom', string='Unit of Measure')
    price_unit = fields.Float(string='Unit Price', tracking=True)
    local_price_unit_currency_id = fields.Many2one('res.currency', string='Local Currency', default=lambda self: self.env.company.currency_id, tracking=True)
    foreign_price_unit = fields.Float(string='Foreign Unit Price', tracking=True)
    foreign_price_unit_currency_id = fields.Many2one('res.currency', string='Foreign Currency', tracking=True)
    vat_and_ait = fields.Selection([('included', 'Included'), ('excluded', 'Excluded')], default='included', string='VAT & AIT')
    price_subtotal = fields.Float(string='Subtotal', compute='onchange_price_subtotal')
    foreign_price_subtotal = fields.Float(string='Foreign Subtotal', default=0.0, tracking=True)
    price_with_tax = fields.Float(string='Price with Tax', default=0.0, tracking=True)
    cs_quotation_order_ids = fields.Many2one('cs.quotation.order', string='Quotation Order')
    qo_partner_id = fields.Many2one('res.partner', related='cs_quotation_order_ids.vendor_id', string="QO Vendor")
    rfq_id = fields.Many2one('request.for.quotation', related='cs_quotation_order_ids.rfq_id')
    requisition_line_id = fields.Many2one('brac.purchase.requisition.line')
    status = fields.Selection([('responsive', 'Responsive'), ('non_responsive', "Non-Responsive")], compute='_compute_status', string='Status')
    cs_status = fields.Selection(
        [
            ('draft', "Draft"), ('approval_pending', "Approval Pending"), ('done', "Approved"), ('cancel', "Rejected"),
        ], sring='CS Status', compute='_compute_cs_status'
    )
    is_award = fields.Boolean(string="Awarded", default=False)

    def cs_vendor_awarded(self):
        for rec in self:
            rec.is_award = True

    @api.onchange('approve_qty', 'is_award')
    def _check_quantity_for_award(self):
        """Check approve_qty is greater than product_qty specific product wise"""
        for rec in self:
            quotation_line_ids = self.env[self._name].sudo().search(
                [('rfq_id', '=', rec.rfq_id.id), ('product_id', '=', rec.product_id.id)]
            )

            if not quotation_line_ids:
                raise ValidationError(_("No quotation lines found for this product."))

            product_qty_sum = sum(qty or 0.0 for qty in quotation_line_ids.mapped('approve_qty'))

            if rec.product_qty < product_qty_sum:
                raise ValidationError(_(
                    "Approved Quantity (%s) is greater than Product Quantity (%s) for product '%s'"
                ) % (product_qty_sum, rec.product_qty, rec.product_id.display_name))


    @api.constrains('price_unit')
    def _check_price(self):
        for rec in self:
            if rec.price_unit <= 0:
                raise ValidationError(_('Price must be greater than 0.'))

    def _compute_cs_status(self):
        for rec in self:
            cs_line = self.env['cs.quotation.line'].search([('qo_line', '=', rec.id), ('cs_id.state', '!=', 'cancel')])
            if cs_line:
                rec.cs_status = cs_line.cs_id.state
            else:
                rec.cs_status = None

    def _compute_status(self):
        for rec in self:
            cs_line = self.env['cs.quotation.line'].search([('qo_line', '=', rec.id), ('cs_id.state', '!=', 'cancel')])
            if cs_line:
                rec.status = cs_line.vendor_status
            else:
                rec.status = None

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.lot_id.lot_number} - {rec.product_id.name}"

    @api.depends('rfq_id')
    def compute_rfq_lines(self):
        for rec in self:
            rec.rfq_line_ids = list(
                set(rec.rfq_id.line_ids.mapped('id')) -
                set(rec.cs_quotation_order_ids.qo_vender_ids.filtered(
                    lambda line: line.id != rec.id).mapped('lot_id.id'))
            )

    @api.depends('price_unit')
    def onchange_price_subtotal(self):
        for line in self:
            line.price_subtotal = line.product_qty * line.price_unit

    @api.onchange('foreign_price_unit')
    def onchange_foreign_price_subtotal(self):
        for line in self:
            line.price_unit = line.cs_quotation_order_ids.local_currency * line.foreign_price_unit
            line.foreign_price_subtotal = line.product_qty * line.foreign_price_unit
