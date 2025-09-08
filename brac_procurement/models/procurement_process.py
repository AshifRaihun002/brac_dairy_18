from datetime import datetime

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ProcurementProcessRequisitionLine(models.Model):
    _name = 'procurement.process.requisition.line'

    requisition_line_id = fields.Many2one('brac.purchase.requisition.line', string='Requisition Line')
    product_uom_qty = fields.Float(string='Quantity', related='requisition_line_id.product_uom_qty')
    product_id = fields.Many2one('product.product', string='Product', related='requisition_line_id.product_id')
    price_unit = fields.Float(string='Unit Price', related='requisition_line_id.price_unit')
    selected = fields.Boolean(
        string='Selected'
    )
    specification = fields.Text(
        string='Specification', related='requisition_line_id.specification'
    )
    uom_id = fields.Many2one(
        comodel_name='uom.uom',
        string='Unit of Measure',
        related='requisition_line_id.uom_id',  # Only show UoMs under the product's UoM category
    )
    subtotal = fields.Float(
        string='Approximate Cost',
        related='requisition_line_id.subtotal',
        store=True
    )
    process_id = fields.Many2one('procurement.process', string='Process')
    is_processed = fields.Boolean(string='Processed', default=False)
    remarks = fields.Text(
        string='Remarks',
        translate=True, related='requisition_line_id.remarks'
    )

    def unlink(self):
        for rec in self:
            if rec.is_processed:
                raise ValidationError(_('This line is already processed.'))

        return super().unlink()


class ProcurementProcessLine(models.Model):
    _name = 'procurement.process.line'
    _description = 'Procurement process Line'

    pp_id = fields.Many2one(
        comodel_name='procurement.process',
        string="PP Reference",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )

    lot_number = fields.Char(string='Lot Number')
    product_id = fields.Many2one(
        comodel_name='product.product',
        string='Product', required=True,
        help='You need to select Product item.',
        ondelete='restrict'
    )
    product_uom_qty = fields.Float(string='Quantity', required=True)
    price_unit = fields.Float(string='Unit Price', required=True)
    specification = fields.Text(string='Specification')
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', compute='_compute_uom_id', store=True)
    subtotal = fields.Float(string='Subtotal', compute='_compute_subtotal', store=True)
    # budget_code = fields.Many2one('crossovered.budget', string='Budget Code', auto_join=True)
    remarks = fields.Text(translate=True)
    requisition_id = fields.Many2one(
        comodel_name='brac.purchase.requisition',
        string='Purchase Requisition',
        default=lambda self: self.env.context.get('requisition_ids')
    )
    requisition_line_id = fields.Many2one(
        comodel_name='brac.purchase.requisition.line',
        string='Requisition Lines',
        domain="""[('requisition_id', '=', requisition_id)]"""
    )

    @api.depends('product_uom_qty', 'price_unit')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.product_uom_qty * line.price_unit

    # @api.depends('product_id')
    # def _compute_uom_id(self):
    #     for line in self:
    #         if line.product_id:
    #             line.uom_id = line.product_id.uom_id.id
    #         else:
    #             line.uom_id = False


class ProcurementProcessSchedule(models.Model):
    _name = 'procurement.process.delivery.schedule'
    _inherit = ['mail.thread']
    _description = 'Procurement Process Delivery Schedule'

    pp_id = fields.Many2one(
        comodel_name='procurement.process',
        string="PP Reference",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )
    product_id = fields.Many2one('product.product', string='Product', required=True, ondelete='restrict')
    delivery_qty = fields.Float(string='Delivery Quantity', required=True)
    receive_date = fields.Datetime(string='Receive Date', required=True)
    delivery_place = fields.Many2one('stock.location', string='Delivery Location', auto_join=True)
    source_location = fields.Many2one('stock.location', string='Source Location', auto_join=True)
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', store=True)

    @api.constrains('product_id', 'delivery_qty')
    def _check_product_and_qty(self):
        for schedule in self:
            pp_line = self.env['procurement.process.line'].search([
                ('pp_id', '=', schedule.pp_id.id),
                ('product_id', '=', schedule.product_id.id)
            ], limit=1)
            if not pp_line:
                raise ValidationError(_('The product %s is not listed in the PP lines.') % schedule.product_id.name)
            if schedule.delivery_qty > pp_line.product_uom_qty:
                raise ValidationError(_(
                    'The delivery quantity (%s) for product %s exceeds the available quantity (%s) in the RFQ line.'
                ) % (schedule.delivery_qty, schedule.product_id.name, pp_line.product_uom_qty))

    @api.depends('product_id')
    def _compute_uom_id(self):
        for line in self:
            if line.product_id:
                line.uom_id = line.product_id.uom_id.id
            else:
                line.uom_id = False


class ProcurementProcess(models.Model):
    _name = 'procurement.process'
    _inherit = ['mail.thread']
    _description = 'Procurement Process'
    _order = 'id desc'

    name = fields.Char(
        string='Reference',
        required=True,
        copy=False,
        tracking=True,
        readonly=True,
        default='/'
    )
    requisition_ids = fields.Many2many(
        comodel_name='brac.purchase.requisition',
        string='Purchase Requisition',
        default=lambda self: self.env.context.get('requisition_ids')
    )
    requisition_line_ids = fields.One2many(
        comodel_name='procurement.process.requisition.line',
        inverse_name='process_id',
        string='Requisition Lines',
    )
    lot_number = fields.Char(string='Lot Number')
    initiator = fields.Many2one(
        comodel_name='res.users',
        string='Initiator',
        auto_join=True,
        default=lambda self: self.env.user.id,
        readonly=True
    )

    department_name = fields.Many2one(
        comodel_name='hr.department',
        string='Department',
        default=lambda self: self.env.user.department_id.id
    )

    state = fields.Selection(
        [
            ('draft', "Draft"),
            ('lot_generated', "Lot Generated"),
            ('confirm', "Confirm"),
            ('done', "Done"),
            ('cancel', "Cancel"),
        ],
        default='draft',
        string="State",
        tracking=True,
        required=True,
        readonly=True
    )

    procurement_method = fields.Selection([
        ('quotation_method', 'Quotation Method'),
        ('framework_purchase', 'Framework Purchase'),
        ('direct_purchase', 'Direct Purchase'),
        ('ltm', 'LTM'),
        ('dp-ss', 'DP-SS'),
        ('otm', 'OTM'),
    ],
        string='Procurement Method',
        required=True,
    )
    remarks = fields.Text(translate=True)

    line_ids = fields.One2many(
        comodel_name='procurement.process.line',
        inverse_name='pp_id',
        string="PP Line",
        copy=True,
        auto_join=True
    )

    delivery_schedule_ids = fields.One2many(
        comodel_name='procurement.process.delivery.schedule',
        inverse_name='pp_id',
        string="Delivery Schedules",
        copy=True,
        auto_join=True
    )

    pp_approval_history_ids = fields.One2many(
        comodel_name='pp.approval.history',
        inverse_name='pp_id',
        string="Approval History",
        copy=True,
        auto_join=True
    )
    last_lot_sequence = fields.Integer(
        string='Last Lot Number',
        default=0
    )
    # is_generate_lot = fields.Boolean(
    #     string='Is Generate Lot',
    #     compute='_compute_is_generate_lot',
    #     store=True
    # )
    rfq_count = fields.Integer(
        string='Is Generate RFQ',
        default=0,
        compute='compute_rfq_line_ids',
        store=True
    )

    ssdp_id = fields.Many2one('single.source.req', string='Single Source Id', tracking=True)
    po_id = fields.Many2one('purchase.order', string='Purchase Order', tracking=True)
    is_show_generate_po = fields.Boolean(string='Is PO In Cancel', compute='_compute_is_show_generate_po')
    ssdp_state = fields.Selection(
        related='ssdp_id.state',
        string='SSDP State',
        store=True,
        readonly=True
    )

    @api.depends('po_id')
    def _compute_is_show_generate_po(self):
        """ Compute the is_show_generate_po field based on the state of the po_id field.
        USE-CASE::
            If po_id is not set, is_show_generate_po is set to True.
            If po_id is set and its state is 'cancel', is_show_generate_po is set to True.
        """

        for record in self:
            if not record.po_id:
                record.is_show_generate_po = True
            elif record.po_id and record.po_id.state == 'cancel':
                record.is_show_generate_po = True
            else:
                record.is_show_generate_po = False

    @api.depends('state')
    def compute_rfq_line_ids(self):
        for record in self:  # Loop through each record in case of multiple records
            record.rfq_count = self.env['request.for.quotation'].search_count(
                [('procurement_id', '=', record.id)]  # Use 'procurement_id' directly
            )

    def action_get_rfq_lines(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Request for quotation',
            'view_mode': 'list,form',
            'res_model': 'request.for.quotation',
            'domain': [('procurement_id.id', '=', self.id)],
            'context': "{'create': False}"
        }

    def action_get_ssdp_lines(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Single Source Direct Purchase',
            'view_mode': 'list,form',
            'res_model': 'single.source.req',
            'domain': [('procurement_id', '=', self.id)],
            'context': "{'create': False}"
        }

    def action_get_po_lines(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Purchase Order',
            'view_mode': 'list,form',
            'res_model': 'purchase.order',
            'domain': [('procurement_id', '=', self.id)],
            'context': "{'create': False}"
        }

    def unlink(self):
        for rec in self:
            if rec.state not in ('draft', 'cancel'):
                raise ValidationError(_('Procurement Process can only be deleted in draft and cancel state'))

        return super().unlink()

    @api.onchange('requisition_ids')
    def onchange_requisition_ids(self):
        self.ensure_one()
        if self.requisition_ids:
            requisition_line_ids = self.requisition_ids.line_ids
            self.requisition_line_ids = [
                [0, 0, {'requisition_line_id': line.id}] for line in requisition_line_ids.filtered(
                    lambda line: not line.procurement_process_line_ids.filtered(
                        lambda line: line.pp_id.state != 'cancel'
                    )
                )
            ]

        else:
            self.requisition_line_ids = [[6, 0, []]]

    @api.model
    def create(self, vals):
        # Generate the sequence number
        if vals.get('name', '/') == '/':
            requested_date = datetime.today().date()
            new_seq = self.env['ir.sequence'].next_by_code('procurement.process', requested_date) or '/'
            # Add your custom string to the sequence number
            custom_string = 'PP-'  # Example custom string
            vals['name'] = new_seq

        # Create the RFQ
        pp = super(ProcurementProcess, self).create(vals)

        return pp

    def add_product_line(self):
        self.line_ids.create({
            'pp_id': self.ids,
            'product_id': False,  # Default value or required initial value
            'product_uom_qty': 0,
            'uom_id': self.env['uom.uom'].search([], limit=1).id,
            'price_unit': 0,
        })

    @api.model
    def _default_product_id(self):
        return self.env['product.product'].search([], limit=1)

    def action_approval_cancel(self):
        for records in self:
            if records.state == 'done':
                raise ValidationError("You cannot cancel Approval Data in 'Done' stage")
            records.state = 'cancel'

    def confirm(self):
        for record in self:
            if record:
                record.sudo().write({"state": "confirm"})
            else:
                raise ValidationError(
                    _("Invalid Fields: To Time \nReason: To Time field required to confirm your RFQ"))

    def action_generate_lot(self):
        # Check if any requisition lines are selected
        selected_lines = self.requisition_line_ids.filtered(lambda rl: rl.selected)
        if not selected_lines:
            raise ValidationError(_("You must select at least one requisition line to generate lots."))

        lot_no = 'Lot' + str(self.last_lot_sequence + 1)
        procurement_line_vals = []

        for line in selected_lines:
            if line.is_processed:
                raise ValidationError(
                    _(
                        "The line with product {} has already been processed and cannot be selected again."
                    ).format(line.product_id.display_name)
                )

            procurement_line_vals += [(0, 0, {
                'pp_id': self.id,
                'lot_number': lot_no,
                'product_id': line.product_id.id,
                'product_uom_qty': line.product_uom_qty,
                'price_unit': line.price_unit,
                'uom_id': line.uom_id.id,
                'specification': line.specification,
                'subtotal': line.subtotal,
                'remarks': line.remarks,
                'requisition_id': line.requisition_line_id.requisition_id.id,
                'requisition_line_id': line.requisition_line_id.id,
            })]

            # Mark the line as processed
            line.is_processed = True

        self.line_ids = procurement_line_vals
        self.last_lot_sequence += 1

        # Deselect all lines
        for line in self.requisition_line_ids:
            line.selected = False

        # Update status
        self.update({'state': 'lot_generated'})

    def reset_lot(self):
        # Remove all lines in procurement.process.line associated with this procurement process
        for rec in self:
            rec.line_ids.unlink()

            # Reset the 'is_processed' field to False for all lines in requisition_line_ids
            for line in rec.requisition_line_ids:
                line.is_processed = False

            # Optionally, you can also reset the last_lot_sequence if needed
            rec.last_lot_sequence = 0
        self.update({'state': 'draft'})

    def action_generate_rfq(self):
        """Note:: Need to implemented target current view redirect rfq"""

        # Loop through each procurement process
        for procurement in self:
            if procurement.procurement_method == 'dp-ss' and procurement.ssdp_state != 'done':
                raise ValidationError(
                    _("Cannot generate RFQ because the SSDP process is not completed. The SSDP state must be 'done'."))

            purchase_types = procurement.requisition_ids.mapped('purchase_type')
            if len(set(purchase_types)) > 1:
                raise ValidationError(_("Multiple requisitions have different purchase types."))

            # Create the RFQ record

            rfq_name = self.env['ir.sequence'].next_by_code('request.for.quotation', datetime.today()) or '/'
            rfq = self.env['request.for.quotation'].create({
                'name': rfq_name,  # Set the name of the RFQ
                'lot_number': procurement.lot_number,
                'initiator': procurement.initiator.id,  # Set the initiator
                'requisition_date': fields.Date.today(),  # Set the requisition date
                'req_ids': procurement.requisition_ids,
                # 'purchase_type': procurement.requisition_ids.purchase_type ,
                'purchase_type': purchase_types[0] if purchase_types else False,
                'state': 'draft',  # Initial state of the RFQ
                'procurement_method': procurement.procurement_method,  # Set the procurement method
                'procurement_id': procurement.id,  # Link to procurement process if necessary
            })

            # Loop through each procurement line and create corresponding RFQ lines
            for line in procurement.line_ids:
                self.env['request.for.quotation.line'].create({
                    'lot_number': line.lot_number,
                    'pp_id': line.pp_id.id,  # Procurement Pprocess reference
                    'pp_line_id': line.id,  # Procurement Pprocess Line reference
                    'product_id': line.product_id.id,  # Product
                    'specification': line.specification,
                    'product_uom_qty': line.product_uom_qty,  # Quantity
                    # 'budget_code': line.budget_code.id,
                    'price_unit': line.price_unit,  # Unit price
                    'uom_id': line.uom_id.id,  # Unit of measure
                    'remarks': line.remarks,
                    'subtotal': line.subtotal,
                    'rfq_id': rfq.id,  # Link to the RFQ
                    'requisition_id': line.requisition_id.id,
                    'requisition_line_id': line.requisition_line_id.id,
                })
            procurement.write({
                'state': 'done'
            })
            # Optionally, log or return the RFQ
        return rfq

    def create_ssdp(self):
        """Generate Single Source Direct Purchase (SSDP) with context for multiple requisitions"""
        # Collect all the line items from all selected requisitions
        if self.ssdp_id and self.ssdp_id.state != 'cancel':
            raise ValidationError(_(
                "A Single Source Direct Purchase (SSDP) has already been created for this procurement process and is in state '%s'. "
                "You cannot create another one unless the existing SSDP is canceled."
            ) % self.ssdp_id.state)

        line_items = []
        for requisition in self.requisition_ids:  # Loop through the Many2many field (multiple requisitions)
            for line in requisition.line_ids:  # Loop through the lines of each requisition
                # Create a dictionary for each line and append it to the line_items list
                line_items.append((0, 0, {
                    'product_id': line.product_id.id,
                    'specification': line.specification,
                    'product_uom_qty': line.product_uom_qty,
                    'requisition_line_id': line.id,
                    'requisition_id': requisition.id,  # Use the current requisition's ID
                    'price_unit': line.price_unit,
                    'uom_id': line.uom_id.id
                }))
        # Return the action to open the form view with the default context values prefilled
        return {
            'type': 'ir.actions.act_window',
            'name': _('Single Source Direct Purchase'),
            'res_model': 'single.source.req',
            'target': 'current',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_req_id': [(6, 0, self.requisition_ids.ids)],  # Pass multiple requisitions in Many2many format
                'default_initiator': self.initiator.employee_id.id,  # Use the initiator of the process
                'state': 'draft',  # Default state for the SSDP
                'default_line_ids': line_items, # Prefill the line items with all the requisition lines
                'default_procurement_id': self.id
            }
        }

    def po_generate(self):
        """Generate Purchase Order with send context
        Note:: Need to modify this function after understand this functionality

        """
        for procurement in self:

            purchase_types = procurement.requisition_ids.mapped('purchase_type')
            if len(set(purchase_types)) > 1:
                raise ValidationError(_("Multiple requisitions have different purchase types."))
            first_bull_station_id = procurement.requisition_ids[:1].bull_station_id.id if procurement.requisition_ids else None

        return {
            'type': 'ir.actions.act_window',
            'name': _('Generate Purchase Order'),
            'res_model': 'purchase.order',
            'target': 'current',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {

                'default_procurement_method': 'direct_purchase',
                'default_procurement_id': self.id,
                'default_purchase_type': purchase_types[0] if purchase_types else False,
                'default_bull_station_id': first_bull_station_id,
                # 'default_requisition_id': self.req_id.id,
                'default_order_line': [(0, 0, {
                    # 'lot_id': line.lot_id.id,
                    'lot_id':self.lot_number,
                    'requisition_id': line.requisition_id.id,
                    'requisition_line_id': line.requisition_line_id.id,
                    'product_id': line.product_id.id,
                    # 'specification': line.specification,
                    'product_qty': line.product_uom_qty,
                    'product_uom': line.uom_id.id,
                    'price_unit': line.price_unit,
                    'name': line.specification,
                }) for line in self.line_ids],
            }
        }


class PurchaseRequisitionLine(models.Model):
    _inherit = 'brac.purchase.requisition.line'

    process_id = fields.Many2one('procurement.process', string='Procurement Process')
