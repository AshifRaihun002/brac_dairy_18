from datetime import datetime

from reportlab.lib.pagesizes import elevenSeventeen

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ProcurementProcessRequisitionLine(models.Model):
    _name = 'procurement.process.requisition.line'
    _description = 'Procurement process Requisition Line'

    requisition_line_id = fields.Many2one('brac.purchase.requisition.line', string='Requisition Line')
    product_uom_qty = fields.Float(string='Quantity')
    product_id = fields.Many2one('product.product', string='Product', )
    price_unit = fields.Float(string='Unit Price')
    selected = fields.Boolean(
        string='Selected'
    )
    specification = fields.Text(
        string='Specification',
    )
    uom_id = fields.Many2one(
        comodel_name='uom.uom',
        string='Unit of Measure',
    )
    subtotal = fields.Float(
        string='Approximate Cost', compute='_compute_subtotal',
        store=True
    )
    process_id = fields.Many2one('procurement.process', string='Process')
    is_processed = fields.Boolean(string='Processed', default=False)
    remarks = fields.Text(
        string='Remarks',
        translate=True
    )

    @api.depends('product_uom_qty', 'price_unit')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.product_uom_qty * line.price_unit


    @api.onchange('product_uom_qty')
    def _check_qo_quantity_validation(self):
        for rec in self:
            if rec.requisition_line_id:
                re_line = rec.requisition_line_id

                allowed_qty = re_line.product_uom_qty - re_line.total_procure_qty

                if rec.product_uom_qty > allowed_qty:
                    raise ValidationError(_(
                        "The ordered quantity (%s) exceeds the remaining quota from the Requisition (%s remaining)."
                    ) % (rec.product_uom_qty, allowed_qty))

    def unlink(self):
        for rec in self:
            if rec.is_processed:
                raise ValidationError(_('This line is already processed.'))

            # Remove the requisition line from requisition_item_ids if it exists
            if rec.process_id and rec.requisition_line_id:
                # Remove the specific requisition_line_id from the Many2many field
                rec.process_id.requisition_item_ids = [(3, rec.requisition_line_id.id)]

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
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', store=True)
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
    last_po_id = fields.Many2one('purchase.order', string='Last PO Ref', ondelete='cascade')
    last_po_qty = fields.Float(string="Last PO Quantity")
    po_unit_price = fields.Float(string="Last Unit Price")
    is_repeat_purchase = fields.Boolean(string='Is Repeat Purchase', compute='_compute_is_repeat_purchase', store=True)
    company_id = fields.Many2one(
        'res.company',
        string="Company",
        compute='_compute_company_id',
        store=True
    )
    fa_order_id = fields.Many2one(
        comodel_name='framework.agreement',
        string="FA Order No",
        related='pp_id.fa_order_id',
        store=True,
        readonly=True
    )

    fa_line_id = fields.Many2one(
        comodel_name='framework.agreement.line',
        string='FA Line',
        domain="[('fp_id', '=', fa_order_id)]"
    )

    fa_quantity = fields.Float(string='FA Quantity')
    fa_unit_price = fields.Float(string='FA Unit Price', related='fa_line_id.price_unit')
    fa_product_id = fields.Many2one(comodel_name='product.product', string='FA Product')
    fa_specification = fields.Text(string='FA Specification')
    fa_line_id = fields.Many2one(
        comodel_name='framework.agreement.line', string='FA Line', domain="[('fp_id', '=', fa_order_id)]",
        compute='_compute_fa_line_id', store=True, readonly=False
    )
    select_vendor_id = fields.Many2one('res.partner', domain=[('is_vendor', '=', True)], string='Select Vendor')

    @api.depends('product_id', 'fa_order_id')
    def _compute_fa_line_id(self):
        """Auto-compute and set FA line based on product and FA order"""
        for record in self:
            if record.product_id and record.fa_order_id and not record.fa_line_id:
                matching_line = self.env['framework.agreement.line'].search([
                    ('fp_id', '=', record.fa_order_id.id),
                    ('product_id', '=', record.product_id.id)
                ], limit=1)
                record.fa_line_id = matching_line.id if matching_line else False

    @api.depends('pp_id.company_id')
    def _compute_company_id(self):
        for line in self:
            if line.pp_id:
                line.company_id = line.pp_id.company_id
            else:
                line.company_id = False

    @api.depends('last_po_id')
    def _compute_is_repeat_purchase(self):
        for rec in self:
            rec.is_repeat_purchase = bool(rec.last_po_id)

    def _check_repeat_purchase_validation(self):
        """Validate repeat purchase quantity only if active config exists"""
        for rec in self:
            if not rec.is_repeat_purchase or not rec.pp_id.partner_id:
                continue

            # Get active configuration
            config = self.env['repeat.purchase.config'].search([
                ('company_id', '=', self.env.company.id),
                ('is_active', '=', True)
            ], limit=1)
            if not config:
                continue

            # Compute minimum allowed quantity based on active config
            min_allowed_qty = rec.last_po_qty * (config.repeat_purchase_percentage / 100.0)

            # Perform validation
            if rec.product_uom_qty < min_allowed_qty:
                raise ValidationError(_(
                    "Repeat Purchase Validation Failed for product '%(product_name)s'!\n"
                    "Last Purchase Quantity: %(last_qty)s\n"
                    "Entered Quantity: %(entered_qty)s\n"
                    "Minimum Allowed Quantity (based on %(percentage)s%%): %(min_qty)s"
                ) % {
                                          'product_name': rec.product_id.display_name,
                                          'last_qty': rec.last_po_qty,
                                          'entered_qty': rec.product_uom_qty,
                                          'min_qty': round(min_allowed_qty, 2),
                                          'percentage': config.repeat_purchase_percentage
                                      })

    def _get_last_po_line_obj(self, product_id, partner_id):
        """This method is used to get last PO line object for specific vendor and product.
        :param product_id: Product ID
        :param partner_id: Vendor ID
        :return: PO Line Object
        """
        domain = [
            ('product_id', '=', product_id),
            ('company_id', '=', self.env.company.id),
            ('state', '=', 'purchase')
        ]

        # Add partner filter if vendor is selected
        if partner_id:
            domain.append(('order_id.partner_id', '=', partner_id))

        po_obj = self.env['purchase.order.line'].search(
            domain, order='id desc', limit=1
        )
        return po_obj

    @api.onchange('product_id', 'product_uom_qty')
    def _onchange_product_id_update_po_info(self):
        """Update last PO info when product changes, based on selected vendor"""
        for rec in self:
            if rec.product_id and rec.pp_id.partner_id:
                partner_id = rec.pp_id.partner_id.id
                po_obj = rec._get_last_po_line_obj(rec.product_id.id, partner_id)
                if po_obj:
                    rec.last_po_id = po_obj.order_id.id
                    rec.po_unit_price = po_obj.price_unit
                    rec.last_po_qty = po_obj.product_qty

                    # Check validation if it's a repeat purchase
                    try:
                        rec._check_repeat_purchase_validation()
                    except ValidationError as ve:
                        # Display warning but allow user to continue
                        return {
                            'warning': {
                                'title': _('Validation Warning'),
                                'message': str(ve)
                            }
                        }
                else:
                    rec.last_po_id = False
                    rec.po_unit_price = 0.0
                    rec.last_po_qty = 0.0

    @api.constrains('product_uom_qty')
    def _check_repeat_purchase_constraint(self):
        """Constraint to enforce repeat purchase validation on save"""
        for rec in self:
            if rec.is_repeat_purchase:
                rec._check_repeat_purchase_validation()

    @api.onchange('pp_id.partner_id')
    def _onchange_partner_id_update_po_info(self):
        """Update last PO info when vendor changes in parent"""
        for rec in self:
            if rec.product_id and rec.pp_id.partner_id:
                partner_id = rec.pp_id.partner_id.id
                po_obj = self._get_last_po_line_obj(rec.product_id.id, partner_id)
                if po_obj:
                    rec.last_po_id = po_obj.order_id.id
                    rec.po_unit_price = po_obj.price_unit
                    rec.last_po_qty = po_obj.product_qty
                else:
                    rec.last_po_id = False
                    rec.po_unit_price = 0.0
                    rec.last_po_qty = 0.0

    @api.depends('product_uom_qty', 'price_unit')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.product_uom_qty * line.price_unit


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

    name = fields.Char(string='Reference', required=False, copy=False, tracking=True, readonly=False, default='/')
    requisition_ids = fields.Many2many(
        comodel_name='brac.purchase.requisition',
        string='Purchase Requisition',
        default=lambda self: self.env.context.get('requisition_ids')
    )
    requisition_item_ids = fields.Many2many(
        comodel_name='brac.purchase.requisition.line',
        string='Purchase Requisition Items',
        default=lambda self: self.env.context.get('requisition_item_ids')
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

    is_report_purchase = fields.Boolean(string='is repeat purchase', default=False)
    previous_po_id = fields.Many2one('purchase.order', string="Previous PO")
    partner_id = fields.Many2one('res.partner', string="Vendor Name")
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, tracking=True)
    fa_order_id = fields.Many2one(
        'framework.agreement',
        string="FA Order No",
    )
    fa_vendor_name = fields.Char(
        string='FA Vendor',
        related='fa_order_id.vendor_name.name',
        readonly=False,
    )
    single_so_order_id = fields.Many2one(
        'single.source.req',
        string='Single Source Order',
        ondelete='set null'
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
    rfq_id = fields.Many2one(
        'request.for.quotation', string='Request for Quotation', compute='_compute_rfq_info', store=True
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

    repeat_purchase_percentage = fields.Float(
        string='Repeat Purchase Percentage',
        compute='_compute_repeat_purchase_percentage',
        help="Configured percentage for repeat purchase validation"
    )

    purchase_order_ids = fields.One2many(
        'purchase.order',
        'procurement_id',
        string='Purchase Orders'
    )

    purchase_order_count = fields.Integer(
        string='Purchase Orders Count',
        compute='_compute_purchase_order_count',
        store=True
    )

    can_create_fa_po = fields.Boolean(
        string='Can Create FA PO',
        compute='_compute_can_create_fa_po',
        store=True
    )
    doc_file = fields.Binary(string="Document File")
    doc_filename = fields.Char(string="File Name")
    attachment_ids = fields.Many2many(
        'ir.attachment', 'procurement_process_ir_attachments_rel',
        'procurement_process_id', 'attachment_id',
        string="Attachments"
    )
    is_same_vendor = fields.Boolean('Is same Vendor?')
    select_vendor_id = fields.Many2one('res.partner', domain=[('is_vendor', '=', True)], string="Select Vendor")

    @api.onchange('is_same_vendor', 'select_vendor_id')
    def select_unselect_vendor_in_line(self):
        for rec in self:
            for line in rec.line_ids:
                if rec.is_same_vendor:
                    line.select_vendor_id = rec.select_vendor_id.id
                else:
                    line.select_vendor_id = None

    @api.depends('procurement_method', 'state', 'purchase_order_ids', 'purchase_order_ids.state')
    def _compute_can_create_fa_po(self):
        for record in self:
            # Basic conditions - must be framework purchase and not done state
            if (record.procurement_method != 'framework_purchase' or
                    record.state == 'done'):
                record.can_create_fa_po = False
                continue

            # If no POs exist, can create
            if record.purchase_order_count == 0:
                record.can_create_fa_po = True
                continue

            # If POs exist, check if ALL are canceled
            all_canceled = all(po.state == 'cancel' for po in record.purchase_order_ids)
            record.can_create_fa_po = all_canceled

    @api.depends('purchase_order_ids')
    def _compute_purchase_order_count(self):
        for record in self:
            record.purchase_order_count = len(record.purchase_order_ids)

    def _compute_repeat_purchase_percentage(self):
        """Compute repeat purchase percentage only if active configuration exists"""
        config = self.env['repeat.purchase.config'].search([
            ('company_id', '=', self.env.company.id),
            ('is_active', '=', True)
        ], limit=1)

        for rec in self:
            if config:
                rec.repeat_purchase_percentage = config.repeat_purchase_percentage
            else:
                rec.repeat_purchase_percentage = 0.0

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

    def _run_repeat_purchase_validation(self):
        """Shared repeat purchase and previous PO validation logic for both confirm and PO generation"""
        for procurement in self:
            # ✅ Check for repeat purchase requirement
            if procurement.is_report_purchase:
                missing_refs = procurement.line_ids.filtered(lambda l: not l.last_po_id)
                if missing_refs:
                    product_names = ", ".join(missing_refs.mapped('product_id.display_name'))
                    raise ValidationError(_(
                        "Repeat Purchase validation failed:\n\n"
                        "The following products do not have a Last Purchase Order reference:\n"
                        "%s\n\n"
                        "You cannot confirm or create a Repeat Purchase order without a previous PO reference."
                    ) % product_names)

            # ✅ Validate previous PO price consistency
            if procurement.previous_po_id:
                procurement._validate_previous_po_prices(procurement)

            # ✅ Get configured repeat purchase percentage
            config = self.env['repeat.purchase.config'].search([
                ('company_id', '=', self.env.company.id),
                ('is_active', '=', True)
            ], limit=1)
            repeat_percentage = config.repeat_purchase_percentage if config else 100

            # ✅ Validate line quantities
            error_messages = []
            for line in procurement.line_ids:
                if line.last_po_id and line.last_po_qty > 0:
                    min_allowed_qty = (line.last_po_qty * repeat_percentage) / 100

                    if line.product_uom_qty > min_allowed_qty:
                        error_messages.append(_(
                            "Product: %(product_name)s\n"
                            "Previous PO Quantity: %(last_qty)s\n"
                            "Your entered quantity: %(entered_qty)s\n"
                            "Maximum allowed quantity: %(min_qty)s (based on %(percentage)s%%)\n"
                            "Please reduce quantity to at least %(min_qty)s or contact administrator."
                        ) % {
                                                  'product_name': line.product_id.display_name,
                                                  'last_qty': line.last_po_qty,
                                                  'entered_qty': line.product_uom_qty,
                                                  'min_qty': min_allowed_qty,
                                                  'percentage': repeat_percentage
                                              })

            if error_messages:
                raise ValidationError(
                    _("Repeat Purchase Validation Failed:\n\n%s") % "\n\n".join(error_messages)
                )

            # ✅ Validate purchase type consistency
            purchase_types = procurement.requisition_ids.mapped('purchase_type')
            if len(set(purchase_types)) > 1:
                raise ValidationError(_("Multiple requisitions have different purchase types."))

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

    @api.onchange('partner_id')
    def _onchange_partner_id_update_lines(self):
        """Update all line PO information when vendor changes"""
        for rec in self:
            if rec.partner_id and rec.line_ids:
                for line in rec.line_ids:
                    if line.product_id:
                        po_obj = line._get_last_po_line_obj(line.product_id.id, rec.partner_id.id)
                        if po_obj:
                            line.last_po_id = po_obj.order_id.id
                            line.po_unit_price = po_obj.price_unit
                            line.last_po_qty = po_obj.product_qty
                        else:
                            line.last_po_id = False
                            line.po_unit_price = 0.0
                            line.last_po_qty = 0.0

    @api.depends('state')
    def compute_rfq_line_ids(self):
        for record in self:  # Loop through each record in case of multiple records
            record.rfq_count = self.env['request.for.quotation'].search_count(
                [('procurement_id', '=', record.id)]  # Use 'procurement_id' directly
            )

    @api.depends('state')
    def _compute_rfq_info(self):
        """Compute RFQ count and get the first RFQ reference"""
        for record in self:
            # Find all RFQs linked to this procurement process
            rfqs = self.env['request.for.quotation'].search([
                ('procurement_id', '=', record.id)
            ])

            record.rfq_count = len(rfqs)
            # Get the first RFQ if exists, otherwise False
            record.rfq_id = rfqs[0].id if rfqs else False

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

    def action_view_purchase_orders(self):
        self.ensure_one()
        action = {
            'type': 'ir.actions.act_window',
            'name': _('Purchase Orders'),
            'view_mode': 'list,form',
            'res_model': 'purchase.order',
            'domain': [('procurement_process_id', '=', self.id)],
            'context': {
                'default_procurement_id': self.id,
                'create': False,
            }
        }

    def action_view_purchase_orders_fa(self):
        """Action to view related purchase orders"""
        self.ensure_one()

        action = {
            'name': _('Purchase Orders'),
            'view_mode': 'list,form',
            'res_model': 'purchase.order',
            'type': 'ir.actions.act_window',
            'domain': [('procurement_id', '=', self.id)],
            'context': {
                'default_procurement_id': self.id,
                'create': False,
            }
        }

        # If there's only one PO, open it directly in form view
        if self.purchase_order_count == 1:
            action.update({
                'view_mode': 'form,list',
                'res_id': self.purchase_order_ids[0].id,
            })

        return action

    def unlink(self):
        for rec in self:
            if rec.state not in ('draft', 'cancel'):
                raise ValidationError(_('Procurement Process can only be deleted in draft and cancel state'))

        return super().unlink()

    # @api.onchange('requisition_ids')
    # def onchange_requisition_ids(self):
    #     self.ensure_one()
    #     if not self.requisition_item_ids and self.requisition_ids:
    #         requisition_line_ids = self.requisition_ids.line_ids
    #         self.requisition_line_ids = [
    #             [0, 0, {'requisition_line_id': line.id}] for line in eligible_lines
    #         ]
    #
    #         # Update Many2many field
    #         self.requisition_item_ids = [(6, 0, eligible_lines.ids)]
    #
    # @api.onchange('requisition_item_ids')
    # def onchange_requisition_item_ids(self):
    #     if self.requisition_item_ids:
    #         requisition_line_ids = self.requisition_item_ids
    #         self.requisition_line_ids = [
    #             [0, 0, {'requisition_line_id': line.id}] for line in requisition_line_ids.filtered(
    #                 lambda line: not line.procurement_process_line_ids.filtered(
    #                     lambda line: line.pp_id.state != 'cancel'
    #                 )
    #             )
    #         ]
    #         self.requisition_ids = requisition_line_ids.requisition_id

    @api.onchange('requisition_ids')
    def onchange_requisition_ids(self):
        if self.env.context.get('skip_onchange'):
            return
        self.ensure_one()
        if not self.requisition_item_ids and self.requisition_ids:
            requisition_line_ids = self.requisition_ids.line_ids
            eligible_lines = requisition_line_ids.filtered(
                lambda req_line: not req_line.procurement_process_line_ids.filtered(
                    lambda proc_line: proc_line.pp_id.state != 'cancel'
                )
            )
            self.requisition_line_ids = [
                [0, 0, {'requisition_line_id': line.id}] for line in eligible_lines
            ]
            self.requisition_item_ids = [(6, 0, eligible_lines.ids)]

    @api.onchange('requisition_item_ids')
    def onchange_requisition_item_ids(self):
        if self.env.context.get('skip_onchange'):
            return
        if self.requisition_item_ids:
            requisition_line_ids = self.requisition_item_ids
            eligible_lines = requisition_line_ids.filtered(
                lambda req_line: not req_line.procurement_process_line_ids.filtered(
                    lambda proc_line: proc_line.pp_id.state != 'cancel'
                )
            )
            self.requisition_line_ids = [
                [0, 0, {'requisition_line_id': line.id}] for line in eligible_lines
            ]
            self.requisition_ids = requisition_line_ids.mapped('requisition_id')

    @api.model_create_multi
    def create(self, vals_list):
        seq_code = 'procurement.process'
        seq_date = fields.Date.context_today(self)  # date to use for year/month placeholders
        for vals in vals_list:
            if vals.get('name', '/') in ('/', False):
                seq = self.env['ir.sequence'].sudo().search([('code', '=', seq_code)], limit=1)
                if seq:
                    # Use context key that works across Odoo versions for date substitution:
                    vals['name'] = self.env['ir.sequence'].with_context(ir_sequence_date=seq_date).next_by_code(
                        seq_code) or '/'
                else:
                    vals['name'] = '/'
        records = super(ProcurementProcess, self).create(vals_list)
        return records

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
            if not record:
                raise ValidationError(
                    _("Invalid Fields: To Time \nReason: To Time field required to confirm your RFQ")
                )
            record._run_repeat_purchase_validation()
            record.sudo().write({"state": "confirm"})

    def action_generate_lot(self):
        # Check if any requisition lines are selected
        selected_lines = self.requisition_line_ids.filtered(lambda rl: rl.selected)
        if not selected_lines:
            raise ValidationError(_("You must select at least one requisition line to generate lots."))

        lot_no = 'Lot' + str(self.last_lot_sequence + 1)
        procurement_line_vals = []
        requisition_lines_to_update = self.env['brac.purchase.requisition.line']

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

            if line.requisition_line_id:
                requisition_lines_to_update |= line.requisition_line_id

                # Bulk update process_state for better performance
        if requisition_lines_to_update:
            requisition_lines_to_update.write({'pro_state': True})

        self.line_ids = procurement_line_vals
        self.last_lot_sequence += 1

        # Deselect all lines
        for line in self.requisition_line_ids:
            line.selected = False

        # Update status
        self.update({'state': 'lot_generated'})

    def create_po_from_framework_agreement(self):
        """Create Purchase Order from Framework Agreement with validations"""
        self.ensure_one()

        # Check if FA is selected and in done state
        if not self.fa_order_id:
            raise ValidationError(_("Please select a Framework Agreement first!"))

        if self.fa_order_id.state != 'done':
            raise ValidationError(_("Selected Framework Agreement must be in 'Approved' state!"))

        # Check if there are lines in procurement process
        if not self.line_ids:
            raise ValidationError(_("No products found in Procurement Process lines!"))

        picking_type = self.env['stock.picking.type'].search([
            ('code', '=', 'incoming'),
            ('warehouse_id.company_id', '=', self.company_id.id),
        ], limit=1)

        if not picking_type:
            raise ValidationError(_("No default receiving location found for company %s!") % self.company_id.name)

        rfq_id = self.fa_order_id.rfq_id.id if self.fa_order_id.rfq_id else False
        procurement_method = self.procurement_method
        concern_department = self.fa_order_id.concern_dept.id

        # Prepare PO values
        po_vals = {
            'partner_id': self.fa_order_id.vendor_name.id,
            'origin': self.name,
            'company_id': self.company_id.id,
            'date_order': fields.Datetime.now(),
            'framework_agreement_id': self.fa_order_id.id,
            'procurement_process_id': self.id,
            'picking_type_id': picking_type.id,
            'rfq_id': rfq_id,
            'procurement_method': procurement_method,
            'procurement_id': self.id,
            'concern_dept': concern_department,
        }

        # Prepare PO line values with validations
        order_lines = []
        for line in self.line_ids:
            # Find matching FA line for the product
            fa_line = self.fa_order_id.line_ids.filtered(
                lambda l: l.product_id == line.product_id
            )

            if not fa_line:
                raise ValidationError(_(
                    "Product %(product)s not found in Framework Agreement %(fa)s!"
                ) % {
                                          'product': line.product_id.display_name,
                                          'fa': self.fa_order_id.name
                                      })

            fa_line = fa_line[0]  # Take the first matching line

            # Calculate remaining quantity on the fly
            remaining_qty = fa_line.product_uom_qty - fa_line.total_po_qty

            # Check if FA line has any remaining quantity
            # if remaining_qty <= 0:
            #     raise ValidationError(_(
            #         "No remaining quantity available for product %(product)s in Framework Agreement!\n"
            #         "Total quantity: %(total)s, Already ordered: %(ordered)s, Remaining: %(remaining)s"
            #     ) % {
            #                               'product': line.product_id.display_name,
            #                               'total': fa_line.product_uom_qty,
            #                               'ordered': fa_line.total_po_qty,
            #                               'remaining': remaining_qty
            #                           })

            # Validate quantity doesn't exceed remaining quantity
            # if line.product_uom_qty > remaining_qty:
            #     raise ValidationError(_(
            #         "Quantity for product %(product)s exceeds remaining quantity in Framework Agreement!\n"
            #         "Requested: %(requested)s, Available: %(available)s\n"
            #         "Total FA quantity: %(total)s, Already ordered: %(ordered)s"
            #     ) % {
            #                               'product': line.product_id.display_name,
            #                               'requested': line.product_uom_qty,
            #                               'available': remaining_qty,
            #                               'total': fa_line.product_uom_qty,
            #                               'ordered': fa_line.total_po_qty
            #                           })

            # Validate price
            # if line.price_unit > fa_line.price_unit:
            #     raise ValidationError(_(
            #         "Unit price for product %(product)s exceeds Framework Agreement price!\n"
            #         "Your price: %(your_price)s, FA price: %(fa_price)s"
            #     ) % {
            #                               'product': line.product_id.display_name,
            #                               'your_price': line.price_unit,
            #                               'fa_price': fa_line.price_unit
            #                           })

            # Prepare PO line values
            line_vals = {
                'requisition_id': line.requisition_id.id,
                'requisition_line_id': line.requisition_line_id.id,
                'product_id': line.product_id.id,
                'product_qty': line.product_uom_qty,
                'price_unit': line.fa_unit_price,
                'name': line.specification or line.product_id.name,
                'product_uom': line.uom_id.id or line.product_id.uom_id.id,
                'framework_agreement_line_id': fa_line.id,
                'procurement_process_line_id': line.id,
                'date_planned': fields.Datetime.now(),
            }

            order_lines.append((0, 0, line_vals))

        po_vals['order_line'] = order_lines

        # Create the purchase order
        purchase_order = self.env['purchase.order'].create(po_vals)

        # Update the procurement process with PO reference
        self.write({
            'po_id': purchase_order.id,
            'partner_id': self.fa_order_id.vendor_name.id,
        })

        # Return action to view the created PO
        return {
            'name': _('Purchase Order'),
            'view_mode': 'form',
            'res_model': 'purchase.order',
            'res_id': purchase_order.id,
            'type': 'ir.actions.act_window',
            'target': 'current',
            'context': {
                'default_procurement_method': procurement_method,
            }
        }

    def create_po_from_single_source(self):
        """Create Purchase Order from Single Source Request with validations"""
        self.ensure_one()

        # Check if Single Source is selected and in done state
        if self.po_id and self.po_id.state != 'cancel':
            raise ValidationError(_(
                "A Purchase Order already exists for this Procurement Process (PO: %s) "
                "and it is not cancelled. You cannot create another PO."
            ) % self.po_id.name)
        if not self.single_so_order_id:
            raise ValidationError(_("Please select a Single Source Request first!"))

        if self.single_so_order_id.state != 'done':
            raise ValidationError(_("Selected Single Source Request must be in 'Approved' state!"))

        # Check if there are lines in procurement process
        if not self.line_ids:
            raise ValidationError(_("No products found in Procurement Process lines!"))

        picking_type = self.env['stock.picking.type'].search([
            ('code', '=', 'incoming'),
            ('warehouse_id.company_id', '=', self.company_id.id),
        ], limit=1)
        concern_dept = False
        if self.requisition_ids:
            # Option 1: take the first requisition’s department
            concern_dept = self.requisition_ids[0].concern_dept.id

        if not picking_type:
            raise ValidationError(_("No default receiving location found for company %s!") % self.company_id.name)

        # Prepare PO values
        po_vals = {
            'partner_id': self.single_so_order_id.supplier_id.id,
            'origin': self.name,
            'company_id': self.company_id.id,
            'date_order': fields.Datetime.now(),
            'single_source_req_id': self.single_so_order_id.id,
            'procurement_process_id': self.id,
            'picking_type_id': picking_type.id,
            'rfq_id': self.rfq_id.id,
            'procurement_method': self.procurement_method,
            'concern_dept': concern_dept,
        }

        # Prepare PO line values with validations
        order_lines = []
        for line in self.line_ids:
            # Find matching Single Source line for the product
            ss_line = self.single_so_order_id.line_ids.filtered(
                lambda l: l.product_id == line.product_id
            )

            if not ss_line:
                raise ValidationError(_(
                    "Product %(product)s not found in Single Source Request %(ss)s!"
                ) % {
                                          'product': line.product_id.display_name,
                                          'ss': self.single_so_order_id.name
                                      })

            ss_line = ss_line[0]  # Take the first matching line

            # Validate price - you can add quantity validation if needed
            if line.price_unit > ss_line.price_unit:
                raise ValidationError(_(
                    "Unit price for product %(product)s exceeds Single Source Request price!\n"
                    "Your price: %(your_price)s, SS price: %(ss_price)s"
                ) % {
                                          'product': line.product_id.display_name,
                                          'your_price': line.price_unit,
                                          'ss_price': ss_line.price_unit
                                      })

            # Prepare PO line values
            line_vals = {
                'product_id': line.product_id.id,
                'product_qty': line.product_uom_qty,
                'price_unit': line.price_unit,
                'name': line.specification or line.product_id.name,
                'product_uom': line.uom_id.id or line.product_id.uom_id.id,
                'single_source_req_line_id': ss_line.id,
                'procurement_process_line_id': line.id,
                'date_planned': fields.Datetime.now(),
            }

            order_lines.append((0, 0, line_vals))

        po_vals['order_line'] = order_lines

        # Create the purchase order
        purchase_order = self.env['purchase.order'].create(po_vals)

        # Update the procurement process with PO reference
        self.write({
            'po_id': purchase_order.id,
            'partner_id': self.single_so_order_id.supplier_id.id,
        })

        # Return action to view the created PO
        return {
            'name': _('Purchase Order'),
            'view_mode': 'form',
            'res_model': 'purchase.order',
            'res_id': purchase_order.id,
            'type': 'ir.actions.act_window',
            'target': 'current',
        }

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
            concern_departments = procurement.requisition_ids.mapped('concern_dept')
            if len(set(concern_departments)) > 1:
                raise ValidationError(_("Multiple requisitions have different concern departments."))

            requesting_department = procurement.requisition_ids.mapped('requesting_dept')
            if len(set(requesting_department)) > 1:
                raise ValidationError(_("Multiple Requisition have Different Concern Department"))

            rfq_name = self.env['ir.sequence'].next_by_code('request.for.quotation', datetime.today()) or '/'
            rfq = self.env['request.for.quotation'].create({
                'name': rfq_name,  # Set the name of the RFQ
                'lot_number': procurement.lot_number,
                'initiator': self.env.user.id,  # Set the initiator
                'requisition_date': fields.Date.today(),  # Set the requisition date
                'req_ids': procurement.requisition_ids,
                # 'purchase_type': procurement.requisition_ids.purchase_type ,
                'purchase_type': purchase_types[0] if purchase_types else False,
                'department_name': requesting_department[0].id if requesting_department else False,
                'technical_partner_id': requesting_department.manager_id.id if requesting_department and requesting_department.manager_id else False,
                'concern_dept': concern_departments[0].id if concern_departments else False,
                'state': 'draft',  # Initial state of the RFQ
                'procurement_method': procurement.procurement_method,  # Set the procurement method
                'procurement_id': procurement.id,  # Link to procurement process if necessary
                'company_id': self.company_id.id,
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
                    'lead_time': line.requisition_line_id.lead_time,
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
                'default_line_ids': line_items,  # Prefill the line items with all the requisition lines
                'default_procurement_id': self.id
            }
        }

    def po_generate(self):
        """Generate Purchase Order with full validation for repeat purchase and previous PO checks."""
        PurchaseOrder = self.env['purchase.order']
        RepeatConfig = self.env['repeat.purchase.config']

        created_po_ids = []
        for procurement in self:
            # 🔹 Step 1: Validate repeat purchase references
            if procurement.is_report_purchase:
                missing_refs = procurement.line_ids.filtered(lambda l: not l.last_po_id)
                if missing_refs:
                    product_names = ", ".join(missing_refs.mapped('product_id.display_name'))
                    raise ValidationError(_(
                        "Repeat Purchase validation failed:\n\n"
                        "The following products do not have a Last Purchase Order reference:\n"
                        "%s\n\n"
                        "You cannot create a Repeat Purchase order without a previous PO reference."
                    ) % product_names)

            # 🔹 Step 2: Validate previous PO pricing if exists
            if procurement.previous_po_id:
                self._validate_previous_po_prices(procurement)

            # 🔹 Step 3: Get repeat purchase configuration (default to 100%)
            config = RepeatConfig.search([
                ('company_id', '=', self.env.company.id),
                ('is_active', '=', True)
            ], limit=1)
            repeat_percentage = config.repeat_purchase_percentage if config else 100

            # 🔹 Step 4: Validate repeat purchase quantities
            error_messages = []
            for line in procurement.line_ids:
                if not (line.last_po_id and line.last_po_qty > 0):
                    continue

                max_allowed_qty = (line.last_po_qty * repeat_percentage) / 100
                if line.product_uom_qty > max_allowed_qty:
                    error_messages.append(_(
                        "Product: %(product_name)s\n"
                        "Previous PO Quantity: %(last_qty)s\n"
                        "Entered Quantity: %(entered_qty)s\n"
                        "Max Allowed Quantity: %(max_qty)s (based on %(percentage)s%%)\n"
                        "Please reduce the quantity or contact the administrator."
                    ) % {
                                              'product_name': line.product_id.display_name,
                                              'last_qty': line.last_po_qty,
                                              'entered_qty': line.product_uom_qty,
                                              'max_qty': max_allowed_qty,
                                              'percentage': repeat_percentage,
                                          })

            if error_messages:
                raise ValidationError(
                    _("Repeat Purchase Validation Failed:\n\n%s") % "\n\n".join(error_messages)
                )

            # 🔹 Step 5: Validate purchase types (must be consistent)
            purchase_types = procurement.requisition_ids.mapped('purchase_type')
            concern_dept_records = procurement.requisition_ids.mapped('concern_dept')
            if len(set(purchase_types)) > 1:
                raise ValidationError(_("Multiple requisitions have different purchase types."))

            if len(set(concern_dept_records)) > 1:
                raise ValidationError(
                    _("Multiple Concern Department In Multiple Requisition must be same Concern Department"))

            # 🔹 Step 6: Common data for PO creation
            rfq_id = False
            if procurement.line_ids and procurement.line_ids[0].last_po_id and procurement.line_ids[
                0].last_po_id.rfq_id:
                rfq_id = procurement.line_ids[0].last_po_id.rfq_id.id

            procurement_method = procurement.procurement_method or 'direct_purchase'

            concern_dept_id = False
            if concern_dept_records:
                # For Many2one fields, we need to pass the ID, not the record
                concern_dept_id = concern_dept_records[0].id

            # 🔹 Step 7: Group lines by vendor to create POs per vendor
            po_data_map = {}
            for line in procurement.line_ids:
                if procurement.is_report_purchase:
                    vendor_id = procurement.partner_id.id if procurement.partner_id else None
                else:
                    vendor_id = line.select_vendor_id.id if line.select_vendor_id else None
                if not vendor_id:
                    raise ValidationError(_("Please select a vendor for all lines before generating the PO."))

                if vendor_id not in po_data_map:
                    po_data_map[vendor_id] = {
                        'partner_id': vendor_id,
                        'procurement_id': procurement.id,
                        'procurement_process_id': self.id,
                        'procurement_method': procurement_method,
                        'purchase_type': purchase_types[0] if purchase_types else False,
                        'concern_dept': concern_dept_id,
                        'previous_po_id': procurement.previous_po_id.id if procurement.previous_po_id else False,
                        'rfq_id': rfq_id,
                        'order_line': [],
                    }

                po_data_map[vendor_id]['order_line'].append({
                    'requisition_id': line.requisition_id.id,
                    'requisition_line_id': line.requisition_line_id.id,
                    'product_id': line.product_id.id,
                    'product_qty': line.product_uom_qty,
                    'product_uom': line.uom_id.id,
                    'price_unit': line.price_unit,
                    'name': line.specification or line.product_id.name,
                    'previous_po_id': line.last_po_id.id if line.last_po_id else None,
                })

            # 🔹 Step 8: Create Purchase Orders
            for vendor_data in po_data_map.values():
                po = PurchaseOrder.sudo().create({
                    'partner_id': vendor_data['partner_id'],
                    'procurement_method': vendor_data['procurement_method'],
                    'procurement_id': vendor_data['procurement_id'],
                    'procurement_process_id': vendor_data['procurement_id'],
                    'purchase_type': vendor_data['purchase_type'],
                    'concern_dept': vendor_data['concern_dept'],
                    'previous_po_id': vendor_data['previous_po_id'],
                    'rfq_id': vendor_data['rfq_id'],
                    'order_line': [(0, 0, line) for line in vendor_data['order_line']],
                })
                created_po_ids.append(po.id)

        # 🔹 Step 9: Return action to show created POs
        return {
            'type': 'ir.actions.act_window',
            'name': _('Generated Purchase Orders'),
            'res_model': 'purchase.order',
            'target': 'current',
            'view_mode': 'list,form',
            'domain': [('id', 'in', created_po_ids)],
            'context': {'create': False},
        }

    def _validate_previous_po_prices(self, procurement):
        """Validate that prices match the previous PO for the same products"""
        previous_po = procurement.previous_po_id

        # Create a mapping of product_id to price from previous PO
        previous_prices = {}
        for line in previous_po.order_line:
            previous_prices[line.product_id.id] = line.price_unit

        # Check each line in current procurement
        for line in procurement.line_ids:
            if line.product_id.id in previous_prices:
                previous_price = previous_prices[line.product_id.id]
                if abs(line.price_unit - previous_price) > 0.01:  # Allow small rounding differences
                    raise ValidationError(_(
                        "Price mismatch for product %s. Previous PO price: %s, Current price: %s. "
                        "Prices must match the previous purchase order."
                    ) % (line.product_id.name, previous_price, line.price_unit))
            else:
                # Product not found in previous PO
                raise ValidationError(_(
                    "Product %s is not present in the referenced previous purchase order %s."
                ) % (line.product_id.name, previous_po.name))


class PurchaseRequisitionLine(models.Model):
    _inherit = 'brac.purchase.requisition.line'

    process_id = fields.Many2one('procurement.process', string='Procurement Process')


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    previous_po_id = fields.Many2one(
        'purchase.order',
        string="Previous PO Reference",
        help="Reference to the previous purchase order for repeat purchases"
    )

    procurement_process_id = fields.Many2one(
        'procurement.process',
        string="Procurement Process",
        help="Reference to the procurement process that created this PO"
    )
    single_source_req_id = fields.Many2one(
        'single.source.req',
        string='Single Source Request',
        ondelete='set null'
    )


# Add to purchase.order.line model
class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    previous_po_id = fields.Many2one(
        related='order_id.previous_po_id',
        string="Previous PO Reference",
        store=True
    )

    procurement_process_line_id = fields.Many2one(
        'procurement.process.line',
        string="Procurement Process Line",
        help="Reference to the procurement process line that created this PO line"
    )

    single_source_req_line_id = fields.Many2one(
        'single.source.req.line',
        string='Single Source Request Line',
        ondelete='set null'
    )
