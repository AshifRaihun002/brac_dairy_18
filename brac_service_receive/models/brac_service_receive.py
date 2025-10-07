from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class ServiceReceiptNote(models.Model):
    _name = 'service.receipt.note'
    _description = 'Service Receipt Note'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    name = fields.Char(
        string='SRN Number',
        required=True,
        copy=False,
        default='New',
        index=True
    )
    purchase_order_id = fields.Many2one(
        'purchase.order',
        string='Purchase Order',
        required=True,
        ondelete='cascade'
    )
    partner_id = fields.Many2one(
        'res.partner',
        string='Vendor',
        related='purchase_order_id.partner_id',
        store=True
    )
    date = fields.Datetime(
        string='Receipt Date',
        default=fields.Datetime.now,
        tracking=True
    )
    user_id = fields.Many2one(
        'res.users',
        string='Responsible',
        default=lambda self: self.env.user
    )

    # New field for completion type
    completion_type = fields.Selection([
        ('quantity', 'Quantity'),
        ('percentage', 'Percentage')
    ], string='Completion Type', default='quantity', required=True, tracking=True)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('received', 'Received'),
        ('done', 'Completed'),
        ('cancel', 'Cancelled')
    ], string='Status', default='draft', tracking=True)

    line_ids = fields.One2many(
        'service.receipt.line',
        'srn_id',
        string='Service Lines'
    )

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company
    )

    # Computed fields
    total_amount = fields.Float(
        string='Total Amount',
        compute='_compute_total_amount',
        store=True
    )

    @api.depends('line_ids.quantity', 'line_ids.unit_price', 'line_ids.completion_percentage',
                 'line_ids.purchase_line_id.price_subtotal', 'completion_type')
    def _compute_total_amount(self):
        for srn in self:
            total = 0.0
            for line in srn.line_ids:
                if srn.completion_type == 'quantity':
                    total += line.quantity * line.unit_price
                else:  # percentage
                    if line.purchase_line_id and line.completion_percentage > 0:
                        # Calculate based on percentage of PO line subtotal
                        po_line_total = line.purchase_line_id.price_subtotal
                        total += (po_line_total * line.completion_percentage) / 100.0
            srn.total_amount = total

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                company_id = vals.get('company_id') or self.env.company.id
                vals['name'] = self.env['ir.sequence'].with_company(company_id).next_by_code(
                    'service.receipt.note', ) or 'New'
        return super(ServiceReceiptNote, self).create(vals_list)

    def action_confirm(self):
        for srn in self:
            if srn.state != 'draft':
                raise UserError(_("Only draft SRNs can be confirmed."))
            srn.write({'state': 'received'})
            srn.message_post(body=_("SRN confirmed and marked as received."))

    def action_done(self):
        for srn in self:
            if srn.state != 'received':
                raise UserError(_("Only received SRNs can be marked as done."))
            srn.write({'state': 'done'})
            srn.message_post(body=_("SRN completed."))

    def action_cancel(self):
        for srn in self:
            if srn.state == 'done':
                raise UserError(_("Completed SRNs cannot be cancelled."))
            srn.write({'state': 'cancel'})
            srn.message_post(body=_("SRN cancelled."))

    def action_draft(self):
        for srn in self:
            if srn.state != 'cancel':
                raise UserError(_("Only cancelled SRNs can be reset to draft."))
            srn.write({'state': 'draft'})
            srn.message_post(body=_("SRN reset to draft."))

    def unlink(self):
        for srn in self:
            if srn.state not in ['draft', 'cancel']:
                raise UserError(_("You cannot delete a SRN that is not in draft or cancelled state."))
        return super().unlink()


class ServiceReceiptLine(models.Model):
    _name = 'service.receipt.line'
    _description = 'Service Receipt Line'

    srn_id = fields.Many2one(
        'service.receipt.note',
        string='Service Receipt',
        ondelete='cascade'
    )
    product_id = fields.Many2one(
        'product.product',
        string='Service',
        required=True
    )
    description = fields.Text(string='Description')
    quantity = fields.Float(string='Quantity', default=1.0)
    unit_price = fields.Float(string='Unit Price')
    purchase_line_id = fields.Many2one(
        'purchase.order.line',
        string='Purchase Order Line'
    )

    # New fields for percentage completion
    completion_percentage = fields.Float(
        string='Completion Percentage',
        default=0.0,
        tracking=True
    )

    # Computed fields
    subtotal = fields.Float(
        string='Subtotal',
        compute='_compute_subtotal',
        store=True
    )

    # Field to show PO line subtotal for reference
    po_line_subtotal = fields.Float(
        string='PO Line Subtotal',
        compute='_compute_po_line_subtotal',
        store=True
    )

    @api.depends('purchase_line_id', 'purchase_line_id.price_subtotal')
    def _compute_po_line_subtotal(self):
        for line in self:
            if line.purchase_line_id:
                line.po_line_subtotal = line.purchase_line_id.price_subtotal
            else:
                line.po_line_subtotal = 0.0

    @api.depends('quantity', 'unit_price', 'completion_percentage', 'purchase_line_id.price_subtotal',
                 'srn_id.completion_type')
    def _compute_subtotal(self):
        for line in self:
            if line.srn_id.completion_type == 'quantity':
                # Standard calculation: quantity * unit_price
                line.subtotal = line.quantity * line.unit_price
            else:
                # Percentage calculation: (PO line subtotal * percentage) / 100
                if line.purchase_line_id and line.completion_percentage > 0:
                    po_line_total = line.purchase_line_id.price_subtotal
                    line.subtotal = (po_line_total * line.completion_percentage) / 100.0
                else:
                    line.subtotal = 0.0

    # Constraints
    @api.constrains('completion_percentage')
    def _check_completion_percentage(self):
        for line in self:
            if line.srn_id.completion_type == 'percentage':
                if line.completion_percentage < 0 or line.completion_percentage > 100:
                    raise ValidationError(_("Completion percentage must be between 0 and 100."))

    # Onchange methods
    @api.onchange('purchase_line_id')
    def _onchange_purchase_line_id(self):
        """Auto-fill product and unit price when PO line is selected"""
        for line in self:
            if line.purchase_line_id:
                line.product_id = line.purchase_line_id.product_id
                line.unit_price = line.purchase_line_id.price_unit
                line.description = line.purchase_line_id.name

    @api.onchange('completion_percentage')
    def _onchange_completion_percentage(self):
        """Update quantity when percentage changes (for percentage type)"""
        for line in self:
            if line.srn_id.completion_type == 'percentage' and line.purchase_line_id:
                # You can set quantity based on percentage if needed
                # For example: if PO line quantity is 100 and percentage is 50%, set quantity to 50
                if line.purchase_line_id.product_qty > 0:
                    line.quantity = (line.purchase_line_id.product_qty * line.completion_percentage) / 100.0