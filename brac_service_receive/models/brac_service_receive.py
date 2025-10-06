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

    @api.depends('line_ids.quantity', 'line_ids.unit_price')
    def _compute_total_amount(self):
        for srn in self:
            srn.total_amount = sum(line.quantity * line.unit_price for line in srn.line_ids)

    # @api.model
    # def create(self, vals):
    #     if vals.get('name', 'New') == 'New':
    #         vals['name'] = self.env['ir.sequence'].next_by_code('service.receipt.note') or 'New'
    #     return super().create(vals)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                company_id = vals.get('company_id') or self.env.company.id
                vals['name'] = self.env['ir.sequence'].with_company(company_id).next_by_code('service.receipt.note',) or 'New'

        # Call super() after processing vals_list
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

    # Computed fields
    subtotal = fields.Float(
        string='Subtotal',
        compute='_compute_subtotal',
        store=True
    )

    @api.depends('quantity', 'unit_price')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.quantity * line.unit_price