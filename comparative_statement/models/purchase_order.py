from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    quotation_order_id = fields.Many2one('quotation.order', string='Quotation Order')
    performance_security_ids = fields.Many2many(
        'performance.security', string='Performance Security',
        compute='get_noal_by_quotation_line_id'
    )
    is_advance_payment = fields.Boolean(string='Advance Payment', default=False)
    advance_type = fields.Selection([('fix_amount', 'Fix Amount'), ('percentage', 'Percentage')], default='fix_amount',
                                    string='Advance Type')
    advance_percentage = fields.Float(string='Advance Percentage', default=0.0)
    advance_amount = fields.Float(string='Advance Amount', default=1.0)

    @api.onchange('is_advance_payment', 'advance_percentage')
    def onchange_is_advance_payment(self):
        for rec in self:
            if not rec.is_advance_payment and rec.quotation_order_id:
                continue
            if rec.advance_type != 'percentage':
                continue
            try:
                amount_before_discount = sum(
                    line.product_qty * line.price_unit
                    for line in rec.order_line
                    if not line.is_global_discount_line
                )
                advance_amount = (rec.advance_percentage * amount_before_discount) / 100
                rec.advance_amount = advance_amount
            except ZeroDivisionError:
                rec.advance_amount = 0.0

    def get_noal_by_quotation_line_id(self):
        self.ensure_one()
        self.performance_security_ids = self.env['performance.security'].sudo().search(
            [('qo_id', '=', self.quotation_order_id.id)], limit=1
        )

    @api.onchange('quotation_order_id')
    def onchange_quotation_order_id(self):

        for rec in self:
            if rec.quotation_order_id:
                rec.order_line = [[6, 0, []]]
                rec.order_line = [(0, 0, {
                    'lot_id': line.lot_id.id,
                    'requisition_line_id': next((
                        rfq_line.requisition_line_id.id for rfq_line in rec.quotation_order_id.rfq_id.line_ids
                        if line.product_id.id == rfq_line.product_id.id), False),
                    'product_id': line.product_id.id,
                    # 'specification': line.specification,
                    'product_qty': line.approve_qty - line.total_po_qty if not line.is_addition_cost else line.product_qty,
                    'product_uom': line.unit_of_measure.id,
                    'price_unit': line.price_unit if rec.quotation_order_id.purchase_process == 'local_purchase' else line.foreign_price_unit,
                    # 'local_currency_id': line.local_price_unit_currency_id.id,
                    # 'foreign_currency': line.price_unit if rec.quotation_order_id.purchase_process != 'local_purchase' else 0.0,
                    # 'foreign_currency_id': line.foreign_price_unit_currency_id.id,
                    # 'foreign_price_subtotal': line.foreign_price_subtotal,
                    'vat_and_ait':line.vat_and_ait,
                    'name': line.specification,
                    'quotation_line_id': line.id
                }) for line in rec.quotation_order_id.qo_vender_ids if line.is_award or line.is_addition_cost]

    def _check_quotation_award_status(self):
        for rec in self:
            # Check if the procurement method is 'quotation_method'
            if not (rec.quotation_order_id and rec.quotation_order_id.procurement_method == 'quotation_method'):
                continue
            for line in rec.order_line:
                q_line = line.quotation_line_id
                if q_line.is_addition_cost or line.is_global_discount_line or line.is_gift:
                    # ignore this line, skip validation
                    continue
                # Check if the line is linked to a quotation and if it's not awarded
                if not q_line.is_award:
                    raise ValidationError(
                        _(
                            "The line for the product '%s' is not awarded in the "
                            "quotation order and cannot be added to the purchase order."
                        ) % line.product_id.display_name
                    )

    def write(self, vals):
        """Override the write method to add validation."""
        res = super(PurchaseOrder, self).write(vals)
        self._check_quotation_award_status()  # Check award status before saving
        return res


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    quotation_line_id = fields.Many2one('quotation.line', string='Qo line')
    procurement_line_id = fields.Many2one('procurement.process.line', string="procurement line")
    is_addition_cost = fields.Boolean(string="Is Addition Service", default=False)

    @api.onchange('foreign_currency')
    def onchange_foreign_price_subtotal(self):
        """When change unit price in DP in PO line this method will be work."""
        for line in self:
            if line.framework_agreement_line_id or line.quotation_line_id:
                line.foreign_price_subtotal = line.product_qty * line.foreign_currency
                continue
            # line.foreign_currency = line.order_id.local_currency * line.price_unit
            line.foreign_price_subtotal = line.product_qty * line.foreign_currency

    @api.constrains('requisition_line_id', 'price_unit', 'product_qty', 'price_subtotal')
    def _check_qo_amount(self):
        for rec in self:
            if rec.quotation_line_id and (round(rec.price_unit, 3) > round(rec.quotation_line_id.price_unit, 3)):
                raise ValidationError(_(
                    'Po Unit price can not be bigger than Quotation Order unit price. Reference: {}'.format(
                        rec.product_id.display_name)
                ))

    @api.onchange('quotation_line_id', 'product_id')
    def _onchange_quotation_line_id(self):
        """Change price_unit, local_price and local_subtotal_price based on quotation_line_id"""
        for rec in self:
            if qo_line := rec.quotation_line_id:
                po = rec.order_id
                rec.price_unit = qo_line.price_unit if po.purchase_process == 'local_purchase' else qo_line.foreign_price_unit
                # rec.foreign_currency = po.local_currency * rec.price_unit # need to recheck
                # rec.foreign_price_subtotal = rec.foreign_currency * rec.product_qty
                # rec.product_qty = qo_line.approve_qty if not qo_line.is_addition_cost else qo_line.product_qty
                rec.quotation_line_id = qo_line.id
                rec.is_addition_cost = qo_line.is_addition_cost

    @api.onchange('product_id')
    def onchange_product_id(self):
        super(PurchaseOrderLine, self).onchange_product_id()
        self._onchange_quotation_line_id()
        self._onchange_requisition_line_id()

    @api.onchange('product_qty')
    def _check_qo_quantity_validation(self):
        for rec in self:
            if rec.quotation_line_id:
                qo_line = rec.quotation_line_id

                allowed_qty = qo_line.approve_qty - qo_line.total_po_qty

                if rec.product_qty > allowed_qty:
                    raise ValidationError(_(
                        "The ordered quantity (%s) exceeds the remaining quota from the quotation (%s remaining)."
                    ) % (rec.product_qty, allowed_qty))

    @api.depends(
        'product_qty', 'product_uom', 'company_id', 'quotation_line_id',
        'framework_agreement_line_id', 'requisition_line_id'
    )
    def _compute_price_unit_and_date_planned_and_name(self):
        super()._compute_price_unit_and_date_planned_and_name()
        self._onchange_quotation_line_id()
        self._onchange_requisition_line_id()

    @api.onchange('requisition_line_id', 'product_id')
    def _onchange_requisition_line_id(self):
        for rec in self:
            if rec.requisition_line_id and rec.order_id.procurement_method == 'direct_purchase':
                rec.price_unit = rec.requisition_line_id.price_unit
                rec.product_qty = rec.requisition_line_id.product_uom_qty


class PerformanceSecurity(models.Model):
    _name = 'performance.security'
    _description = 'Performance Security'
    qo_id = fields.Many2one('quotation.order', string='Quotation Order')
    noal_id = fields.Many2one('notification.award.letter', string='Notification Award Letter')
    ps_number = fields.Char(string='Performance Security No', related='noal_id.ps_number', store=True)
    ps_amount = fields.Float(string='Performance Security Amount', related='noal_id.ps_amount', store=True)
    ps_date = fields.Datetime(string='Performance Security Date', related='noal_id.ps_date', store=True)
