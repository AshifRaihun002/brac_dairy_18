from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    quote_id = fields.Many2one(related='purchase_id.quotation_order_id', store=True)
    quote_date = fields.Datetime(related='quote_id.create_date', string='Quote Date', store=True)
    purchase_type = fields.Selection(related='purchase_id.purchase_type', store=True)
    gate_entry_no = fields.Char(string='Gate Entry No.', default='')
    gate_entry_date = fields.Date(string='Gate Entry Date', default=fields.Date.today())
    name_of_transporter = fields.Char(string='Name of the Transporter')
    transport_category = fields.Many2one('transport.category', string='Transport Category')
    vat_challan_no = fields.Char(string='VAT Challan No.', default='')
    invoice_number = fields.Char(string='Invoice Number', default='', copy=False)
    invoice_date = fields.Date(string='Invoice Date', default=fields.Date.today())
    manufacturer_id = fields.Many2one('res.partner', string='Manufacturer')
    inspection_date = fields.Date(string='Inspection Date', default=fields.Date.today())
    vehicle_number = fields.Char(string='Vehicle Number')
    way_bill_no = fields.Char(string='Way Bill No.')
    way_bill_date = fields.Date(string='Way Bill Date.')
    dc_no = fields.Char(string='DC No.', default='')
    dc_date = fields.Date(string='DC Date')
    file_no = fields.Char(string='File No.')
    vendor_qc_rating_ids = fields.One2many(
        'stock.picking.qc.rating', 'picking_id', string='Vendor Rating(QC)',
    )
    vendor_store_rating_ids = fields.One2many(
        'stock.picking.store.rating', 'picking_id', string='Vendor Rating(Store)'
    )
    receive_summary_ids = fields.One2many('receive.summary', 'picking_id', string='Receive Summary')

    @api.constrains('invoice_number')
    def _check_unique_number(self):
        for record in self:
            if record.picking_type_code == 'incoming':
                if record.invoice_number:
                    exist = self.search([
                        ('invoice_number', '=', record.invoice_number),
                        ('id', '!=', record.id)
                    ], limit=1)
                    if exist:
                        raise ValidationError(_('Invoice Number "%s" already exists!') % record.invoice_number)


    @api.model
    def default_get(self, field_list):
        res = super().default_get(field_list)

        company_id = self.env.company.id

        # --- Store Criteria ---
        store_criteria = self.env['vendor.criteria.rating'].search([
            ('type', '=', 'store'),
            ('company_id', '=', company_id)
        ])
        res['vendor_store_rating_ids'] = [
            (0, 0, {
                'point': crit.point,
                'criteria_id': crit.id,
                'weight': crit.weight,
                'score': 0.0,
                'comment': '',
                'company_id': company_id,
            }) for crit in store_criteria
        ]

        # --- QC Criteria ---
        qc_criteria = self.env['vendor.criteria.rating'].search([
            ('type', '=', 'quality'),
            ('company_id', '=', company_id)
        ])
        res['vendor_qc_rating_ids'] = [
            (0, 0, {
                'point': crit.point,
                'criteria_id': crit.id,
                'weight': crit.weight,
                'score': 0.0,
                'comment': '',
                'company_id': company_id,
            }) for crit in qc_criteria
        ]

        return res

    def action_generate_qc_history(self):
        """Delete existing QC history and rebuild from quality.check records."""
        for picking in self:
            if any(qc.quality_state == 'none' for qc in picking.check_ids):
                raise ValidationError(_("All Quality Checks must be completed."))
            lines = []
            # gather fail qty per product from quality.check (lowest or sum)
            fail_by_product = {}
            for qc in picking.check_ids:
                if qc.product_id:
                    # here you can implement your "lowest" or "sum" rule
                    fail_by_product.setdefault(qc.product_id.id, []).append(qc)

            # build history records (not written to DB, just for view)
            for product_id, qcs in fail_by_product.items():
                # for demo: take min fail qty = 1 per check; adjust as per your model
                fail_qty = sum(qc.qty_line for qc in qcs if qc.quality_state == 'fail')
                # get picking qty for that product
                picking_qty = sum(picking.move_ids_without_package.filtered(
                    lambda m: m.product_id.id == product_id).mapped('quantity'))
                pass_qty = picking_qty - fail_qty

                lines.append((0, 0, {
                    'product_id': product_id,
                    'fail_quantity': fail_qty,
                    'pass_quantity': pass_qty,
                    'hold_quantity': 0.0,
                }))

            # picking.qc_history_ids = lines
            picking.write({'qc_history_ids': lines,
                           'qc_state': 'qc_done'})

        return True

    def store_confirm(self):
        if any(line.received_qty <= 0 for line in self.receive_summary_ids):
            raise ValidationError(_("Receiving Quantity must be Gretter than Zero"))
        super(StockPicking, self).store_confirm()

    def _create_backorder(self):
        backorders = super()._create_backorder()

        # Create ReceiveSummary records for the backorders
        for backorder in backorders:
            for move in backorder.move_ids:
                purchase_line = move.purchase_line_id
                purchase_order = move.purchase_line_id.order_id if move.purchase_line_id else False

                receive_summary_vals = {
                    'product_id': move.product_id.id,
                    'po_id': purchase_order.id if purchase_order else False,
                    'po_line_id': purchase_line.id if purchase_line else False,
                    'picking_id': backorder.id,
                    'po_qty': purchase_line.product_qty if purchase_line else 0.0,
                    'uom_id': move.product_uom.id,
                    'received_qty': move.product_uom_qty,
                    'dc_qty': 0.0,
                    'move_id': move.id,
                }

                self.env['receive.summary'].create(receive_summary_vals)

        return backorders


class StockPickingQCRating(models.Model):
    _name = 'stock.picking.qc.rating'
    _description = 'Stock Picking QC Rating'

    picking_id = fields.Many2one('stock.picking', string='Picking')
    point = fields.Char(string='Point')
    weight = fields.Float(string='Weight(%)')
    score = fields.Float(string='Score')
    weight_score = fields.Float(sting='Width_Score', compute='_compute_weight_score', store=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    criteria_id = fields.Many2one('vendor.criteria.rating', string='Criteria',
                                  domain="[('type', '=', 'quality'), ('company_id', '=', company_id)]")
    comment = fields.Text(string='Comment')

    @api.depends('weight', 'score')
    def _compute_weight_score(self):
        for rec in self:
            try:
                rec.weight_score = (rec.weight / 100) * rec.score
            except ZeroDivisionError:
                rec.weight_score = 0.0


class StockPickingStoreRating(models.Model):
    _name = 'stock.picking.store.rating'
    _description = 'Stock Picking Store Rating'

    picking_id = fields.Many2one('stock.picking', string='Picking')
    point = fields.Char(string='Point')
    weight = fields.Float(string='Weight(%)', default=0.0)
    score = fields.Float(string='Score', default=0.0)
    weight_score = fields.Float(sting='Width_Score', compute='_compute_weight_score', store=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    criteria_id = fields.Many2one('vendor.criteria.rating', string='Criteria',
                                  domain="[('type', '=', 'store'), ('company_id', '=', company_id)]")
    comment = fields.Text(string='Comment')

    @api.depends('weight', 'score')
    def _compute_weight_score(self):
        for rec in self:
            try:
                rec.weight_score = (rec.weight / 100) * rec.score
            except ZeroDivisionError:
                rec.weight_score = 0.0


class TransportCategory(models.Model):
    _name = 'transport.category'
    _description = 'Transport Category'

    name = fields.Char(string='Name')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)


class ReceiveSummary(models.Model):
    _name = 'receive.summary'
    _description = 'Receive Summary'

    product_id = fields.Many2one('product.product', string='Product')
    po_id = fields.Many2one('purchase.order', string='Purchase Order')
    po_line_id = fields.Many2one('purchase.order.line', string='Purchase Order Line')
    picking_id = fields.Many2one('stock.picking', string='Stock Picking')
    po_qty = fields.Float(string='PO Qty')
    uom_id = fields.Many2one(
        comodel_name='uom.uom',
        string='Unit of Measure',
        required=False,
    )
    received_qty = fields.Float(string='Receive Qty')
    dc_qty = fields.Float(string='DC Qty')
    approved_qty = fields.Float(sting='QC Approved Qty', compute="_approve_qty")

    move_id = fields.Many2one('stock.move', string='Stock Move', compute='_compute_move_id', store=True)
    fail_qty = fields.Float(string="Fail Qty", compute="_approve_qty")

    @api.depends('received_qty', 'fail_qty')
    def _approve_qty(self):
        for rec in self:
            qc_done = True
            rec.approved_qty = sum(c.qty_line for c in rec.picking_id.check_ids if
                                   c.quality_state == 'pass' and c.product_id == rec.product_id and c.test_type_id.technical_name == 'passfail')
            rec.fail_qty = rec.received_qty - rec.approved_qty
            if rec.move_id and rec.approved_qty > 0:
                # Find checks that belong to this specific move
                matching_checks = rec.move_id.picking_id.check_ids.filtered(
                    lambda check: check.move_line_id.move_id == rec.move_id and check.quality_state == 'pass'
                )

                # If there are matching checks, set picked = True
                if matching_checks:
                    rec.move_id.picked = True
                else:
                    rec.move_id.picked = False
            # for line in rec.receive_summary_ids:
            #     if line.received_qty == line.approved_qty + line.fail_qty:
            if rec.picking_id.qc_state == 'qc_pending':
                if any(line.received_qty != line.approved_qty + line.fail_qty or line.received_qty == 0 for line in
                       rec.picking_id.receive_summary_ids):
                    rec.picking_id.qc_state = 'qc_pending'
                else:
                    rec.picking_id.qc_state = 'qc_done'

    # @api.depends('move_id')
    # def _compute_fail_qty(self):
    #     for rec in self:
    #          = sum(c.qty_line for c in rec.picking_id.check_ids if c.quality_state == 'fail' and c.product_id == rec.product_id)

    @api.depends('po_line_id', 'picking_id')
    def _compute_move_id(self):
        """Find the matching stock move based on PO line + picking."""
        for rec in self:
            move = self.env['stock.move'].search([
                ('purchase_line_id', '=', rec.po_line_id.id),
                ('picking_id', '=', rec.picking_id.id),
                ('product_id', '=', rec.product_id.id)
            ], limit=1)
            rec.move_id = move

    @api.onchange('received_qty')
    def _onchange_received_qty(self):
        """If user changes Receive Qty, update linked stock move done qty."""
        for rec in self:
            if rec.move_id:
                rec.move_id.write({'quantity': rec.received_qty})
