from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import ValidationError, UserError


class QuotationEvaluationCriteria(models.Model):
    _name = 'quotation.evaluation.criteria'
    _description = 'Quotation Evaluation Criteria'

    name = fields.Char(
        string='Criteria Name'
    )
    evaluation_type = fields.Selection([
        ('financial', "Financial"),
        ('technical', "Technical"),
        ('legal', "Legal"),
    ], default='financial', string="Type", required=True)
    received = fields.Boolean(default=False, string='Received?')
    attachment_id = fields.Binary(string='Attachment')
    quotation_id = fields.Many2one('cs.quotation.order', string='Quotation Order')


class TenderSubmissionCriteria(models.Model):
    _name = 'quotation.tender.submission.criteria'

    name = fields.Char(
        string='Criteria Name'
    )
    tender_submission_type = fields.Selection(
        [
            ('both', "Both"),
            ('farm', "Farm"),
            ('individual', "Individual"),
        ],
        default='farm', string="Type", required=True
    )
    received = fields.Boolean(default=False, string='Received?')
    attachment_id = fields.Binary(string='Attachment')
    quotation_id = fields.Many2one('cs.quotation.order', string='Quotation Order')


class QuotationOrder(models.Model):
    _name = 'cs.quotation.order'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'analytic.mixin']
    _description = 'Quotation Order'
    _order = 'id desc'

    name = fields.Char(
        string='Quotation ID',
        default=lambda self: _('New'),
        copy=False, readonly=True, tracking=True
    )
    partner_ref = fields.Char(string='Vendor Reference')
    rfq_id = fields.Many2one(
        'request.for.quotation',
        string='Request For Quotation'
    )
    procurement_method = fields.Selection(related='rfq_id.procurement_method', store=True)
    expected_delivery_date = fields.Date(
        string='Expected Delivery Date', tracking=True
    )
    payment_terms = fields.Char(string='Payment Terms')
    position = fields.Char(string='Position', tracking=True)
    cs_lines = fields.Many2one(
        'comparative.statement', string='CS'
    )
    qo_vender_ids = fields.One2many(
        'cs.quotation.order.vendor',
        'cs_quotation_order_ids',
        string='Quotation Order Vendor'
    )
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, tracking=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
        ('done', "Approved"),
        ('cancel', 'Rejected'),
    ], default='draft', string='State', tracking=True)
    price_history_ids = fields.One2many(
        'price.history', 'qo_id',
        string='Price History'
    )
    evaluation_criteria_ids = fields.One2many(
        'quotation.evaluation.criteria',
        'quotation_id'
    )
    tender_submission_criteria_ids = fields.One2many(
        'quotation.tender.submission.criteria',
        'quotation_id'
    )
    po_count = fields.Integer(
        string='Purchase Order count',
        default=0,
        compute='compute_po_count'
    )
    is_create_po = fields.Boolean(string="Create Purchase Order", compute='compute_po_count')
    need_update = fields.Boolean(string='CS Need update', default=True)

    purchase_process = fields.Selection(
        [
            ('local_purchase', 'Local'),
            ('foreign_purchase', 'Foreign')
        ],
        string='Currency Type',
        default='local_purchase',
        required=True
    )
    # is_foreign = fields.Boolean(string='Foreign Purchase/Vendor', default=False, tracking=True)
    local_currency = fields.Float(string="Conversion Rate", default=0.0, tracking=True)
    local_currency_id = fields.Many2one(
        'res.currency', string='Local Currency',
        default=lambda self: self.env.company.currency_id, tracking=True
    )
    foreign_currency_id = fields.Many2one('res.currency', string='Foreign Currency', tracking=True)
    noal_count = fields.Integer(
        string='NOAL Count',
        default=0,
        compute='compute_noal_count'
    )

    all_line_done = fields.Boolean(
        string="All Lines Done",
        compute="_compute_all_line_done",
        store=True
    )
    is_late_submission = fields.Boolean(string='Late Submission', default=False)
    late_submission_date = fields.Datetime(string='Late Submission Date')
    late_submission_reason = fields.Text(string='Reason for Late Submission')
    submitted_by_user_id = fields.Many2one('res.users', string='Submitted By')
    submission_timestamp = fields.Datetime(string='Submission Time')
    vendor_id = fields.Many2one(
        'res.partner',
        string='Vendor',
        required=True,
        tracking=True,
        domain="[('id', 'in', available_vendor_ids)]"
    )

    available_vendor_ids = fields.Many2many(
        'res.partner',
        string='Available Vendors',
        compute='_compute_available_vendors'
    )

    @api.depends('rfq_id')
    def _compute_available_vendors(self):
        for record in self:
            if record.rfq_id:
                vendor_ids = record.rfq_id.vendor_assignment_ids.mapped('vendor_id').ids
                record.available_vendor_ids = [(6, 0, vendor_ids)]
            else:
                record.available_vendor_ids = False

    @api.onchange('rfq_id')
    def _onchange_rfq_id(self):
        """Clear vendor when RFQ changes"""
        self.vendor_id = False

    @api.depends('qo_vender_ids.cs_status')  # Explicit dependency
    def _compute_all_line_done(self):
        """Compute whether all lines have `cs_status` set to 'done'."""
        for record in self:
            # If there are no lines, `all_line_done` should be False.
            if not record.qo_vender_ids:
                record.all_line_done = False
            else:
                # Check if all `cs_status` fields in `qo_vender_ids` are 'done'.
                record.all_line_done = all(
                    line.cs_status == 'done' for line in record.qo_vender_ids
                )

    def compute_noal_count(self):
        self.ensure_one()
        self.noal_count = self.env['notification.award.letter'].search_count(
            [('quotation_order_id', '=', self.id)]
        )

    def action_get_noal(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'NOAL',
            'view_mode': 'list,form',
            'res_model': 'notification.award.letter',
            'domain': [('quotation_order_id', '=', self.id)],
            'context': "{'create': False}"
        }

    def write(self, vals):
        """Override write to update all_line_done based on the status of all lines."""
        res = super(QuotationOrder, self).write(vals)
        for record in self:
            # Only update `all_line_done` if it is not already set correctly
            if all(line.cs_status == 'done' for line in record.qo_vender_ids):
                if not record.all_line_done:  # Only update if it's not already True
                    record.all_line_done = True
            else:
                if record.all_line_done:  # Only update if it's not already False
                    record.all_line_done = False
        return res

    @api.onchange('local_currency')
    def onchange_local_currency(self):
        for rec in self:
            if rec.purchase_process == 'local_purchase':
                continue
            qo_line_ids = rec.qo_vender_ids
            for line in qo_line_ids:
                # for local currency
                line.price_unit = line.foreign_price_unit * rec.local_currency
                line.local_price_unit_currency_id = rec.local_currency_id.id
                # for foreign currency
                line.foreign_price_unit_currency_id = rec.foreign_currency_id.id

    @api.onchange('local_currency_id', 'foreign_currency_id')
    def get_local_and_foreign_currecy(self):
        for rec in self:
            if rec.purchase_process == 'local_purchase':
                continue
            qo_line_ids = rec.qo_vender_ids
            for line in qo_line_ids:
                # for local currency
                line.local_price_unit_currency_id = rec.local_currency_id.id
                # for foreign currency
                line.foreign_price_unit_currency_id = rec.foreign_currency_id.id

    def count_po_by_qo_id(self, qo_id) -> int:
        """Count purchase order based on quotation order `ID`"""
        return self.env['purchase.order'].search_count(
            [('quotation_order_id.id', '=', qo_id)]
        )

    @api.onchange('rfq_id')
    def onchange_rfq_id(self):
        for rec in self:
            if rec.rfq_id:
                rec.evaluation_criteria_ids = [
                    [
                        0, 0, {'name': a.name, 'evaluation_type': a.brac_evaluation_type}
                    ] for a in rec.rfq_id.default_evaluation_criteria_ids
                ]

                rec.evaluation_criteria_ids = [
                    [0, 0, {'name': a.name, 'evaluation_type': a.evaluation_type}
                     ] for a in rec.rfq_id.additional_evaluation_criteria_ids
                ]

                rec.tender_submission_criteria_ids = [
                    [0, 0, {'name': a.name, 'tender_submission_type': a.tender_submission_type}
                     ] for a in rec.rfq_id.default_tender_criteria_ids
                ]

                rec.tender_submission_criteria_ids = [
                    [0, 0, {'name': a.name, 'tender_submission_type': a.tender_submission_type}
                     ] for a in rec.rfq_id.brac_tender_submission_id
                ]

    @api.depends('is_create_po')
    def compute_po_count(self):
        for rec in self:
            count = self.count_po_by_qo_id(rec.id)
            rec.is_create_po = True if count > 0 else False
            rec.po_count = count

    def action_get_po(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Purchase Order',
            'view_mode': 'list,form',
            'res_model': 'purchase.order',
            'domain': [('quotation_order_id', '=', self.id)],
            'context': "{'create': False}"
        }

    @api.depends('rfq_id')
    def _compute_default_evaluation_criteria(self):
        for rec in self:
            if rec.rfq_id and rec.rfq_id.default_evaluation_criteria_ids:
                rec.default_evaluation_criteria_ids = rec.rfq_id.default_evaluation_criteria_ids
            else:
                # Assign an empty recordset if no related records found
                rec.default_evaluation_criteria_ids = [(5, 0, 0)]

    @api.depends('rfq_id')
    def _compute_brac_evaluation_criteria(self):
        for rec in self:
            if rec.rfq_id and rec.rfq_id.brac_evaluation_id:
                rec.brac_evaluation_id = rec.rfq_id.brac_evaluation_id
            else:
                # Assign an empty recordset if no related records found
                rec.brac_evaluation_id = [(5, 0, 0)]

    @api.model
    def create(self, vals):
        """ Create a sequence for the quotation model and handle late submissions """
        # Check if this is a late submission from context
        is_late_submission = self.env.context.get('default_is_late_submission', False)
        late_submission_date = self.env.context.get('default_late_submission_date', False)

        # Generate sequence number if needed
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('cs.quotation.order')

        # Create the quotation order first
        quotation_order = super(QuotationOrder, self).create(vals)

        # If it's a late submission, create the log record
        if is_late_submission and quotation_order.rfq_id and quotation_order.vendor_id:
            # Create late submission log
            self.env['late.quotation.submission.log'].create({
                'rfq_id': quotation_order.rfq_id.id,
                'quotation_order_id': quotation_order.id,
                'vendor_id': quotation_order.vendor_id.id,
                'submission_deadline': quotation_order.rfq_id.tender_submission_date,
                'actual_submission_date': late_submission_date or fields.Datetime.now(),
                'submitted_by_user_id': self.env.user.id,
                'reason': 'Submitted after deadline'  # You can make this configurable
            })

            # Update the quotation order with late submission info
            quotation_order.write({
                'is_late_submission': True,
                'late_submission_date': late_submission_date or fields.Datetime.now()
            })

        return quotation_order

    @api.constrains('vendor_id', 'rfq_id', 'qo_vender_ids')
    def _check_duplicate_vendor_product_rfq(self):
        for record in self:
            for line in record.qo_vender_ids:
                # Search for an existing quotation with the same vendor, product, rfq, and rfq line
                existing_quotation = self.env['cs.quotation.order'].search([
                    ('vendor_id', '=', record.vendor_id.id),
                    ('rfq_id', '=', record.rfq_id.id),
                    ('qo_vender_ids.product_id', '=', line.product_id.id),
                    ('qo_vender_ids.lot_id', '=', line.lot_id.id),  # Assuming `lot_id` represents `rfq_line_id`
                    ('id', '!=', record.id),
                    ('state', '!=', 'cancel')  # Exclude current record to avoid self-matching
                ], limit=1)

                if existing_quotation:
                    raise ValidationError(
                        _('A quotation order for vendor %s, product %s, RFQ %s, and RFQ line %s already exists. '
                          'You cannot create multiple quotations for the same vendor, product, and RFQ line.')
                        % (record.vendor_id.name, line.product_id.name, record.rfq_id.name, line.lot_id.id)
                    )

    def confirm(self):
        for record in self:
            # Check if this is a late submission
            if record.is_late_submission:
                # Create log entry for late submission
                self.env['late.quotation.submission.log'].create({
                    'rfq_id': record.rfq_id.id,
                    'quotation_order_id': record.id,
                    'vendor_id': record.vendor_id.id,
                    'submission_deadline': record.rfq_id.tender_submission_date,
                    'actual_submission_date': record.late_submission_date or fields.Datetime.now(),
                    'submitted_by_user_id': self.env.user.id,
                    'reason': record.late_submission_reason
                })

            # Update the responded status in RfqVendorAssignment
            if record.rfq_id and record.vendor_id:
                vendor_assignment = self.env['rfq.vendor.assignment'].search([
                    ('rfq_id', '=', record.rfq_id.id),
                    ('vendor_id', '=', record.vendor_id.id)
                ], limit=1)

                if vendor_assignment:
                    vendor_assignment.write({
                        'responded': True,
                        'responded_date': fields.Datetime.now()
                    })

            # Update submission info
            record.write({
                'submitted_by_user_id': self.env.user.id,
                'submission_timestamp': fields.Datetime.now(),
                'state': 'confirm'
            })

    def approved(self):
        for record in self:
            record.state = 'done'

    def cancel(self):
        for record in self:
            record.state = 'cancel'

    def price_negotiation(self):
        """Handles the Price Negotiation wizard, excluding lines with CS in 'done' state."""
        # Gather lines eligible for price negotiation
        negotiable_lines = []
        non_negotiable_products = []
        negotiable_lines_status = {}

        for qo_line in self.qo_vender_ids:
            cs = self.env['comparative.statement'].search(
                [('rfq_line_id', '=', qo_line.lot_id.id), ('state', '!=', 'cancel')]
            )
            if cs and cs.state == 'done':
                # Collect non-negotiable product names for validation
                non_negotiable_products.append(qo_line.product_id.name)
            else:
                # Add negotiable lines to context
                negotiable_lines.append(qo_line.id)
                negotiable_lines_status[qo_line.id] = cs.state if cs else 'not_available'

        # If no negotiable lines are found, raise a validation error
        if not negotiable_lines:
            raise ValidationError(
                _('Price negotiation cannot proceed because all comparative statements are already approved for this quotation order.')
            )

        # Optionally warn about excluded products (not mandatory)
        if non_negotiable_products:
            warning_message = _(
                "The following products have approved comparative statements and are excluded from price negotiation: %s."
            ) % ", ".join(non_negotiable_products)
            # Optionally, you can log or notify the user about these exclusions

        # Open the Price Negotiation wizard with negotiable lines only
        return {
            'type': 'ir.actions.act_window',
            'name': _('Price Negotiation'),
            'res_model': 'price.negotiation',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_qo_id': self.id,
                'negotiable_lines': negotiable_lines,
                'negotiable_lines_status': negotiable_lines_status,# Pass negotiable line IDs to the wizard
            },
        }

    def fa_get_action(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Framework Agreement',
            'res_model': 'framework.agreement',
            'view_mode': 'list,form',
            'domain': [('quotation_order_id.id', '=', self.id)],
            'context': "{'create': False}"
        }

    def create_fa(self):
        """Generate Framework Agreement with send context
        Note:: Need to understatnd about noal_line field like data not automatic fillup.
        """
        existing_fa = self.env['framework.agreement'].search([
            ('quotation_order_id', '=', self.id),
            ('state', '!=', 'cancel')
        ], limit=1)

        if existing_fa:
            raise ValidationError(
                _('A Framework Agreement already exists for this Quotation Order and is not in a canceled state.'))

        is_award = any(self.qo_vender_ids.filtered(lambda l: l.is_award))
        if not is_award:
            raise ValidationError('You need to award comparative statement first!')

        if self.rfq_id.procurement_method != 'framework_purchase':
            raise ValidationError('You have to choose Framework Purchase in RFQ.')
        # if not all(l.cs_status == 'done' for l in self.qo_vender_ids):
        #     raise ValidationError("CS is not Approved for all products")
        return {
            'type': 'ir.actions.act_window',
            'name': _('Framework Agreement'),
            'res_model': 'framework.agreement',
            'target': 'current',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_quotation_order_id': self.id,
                'default_rfq_id': self.rfq_id.id,
                'default_vendor_name': self.vendor_id.id,
                'default_has_foreign': True if self.purchase_process != 'local_purchase' else False,
                'default_local_currency': self.local_currency if self.purchase_process != 'local_purchase' else 0.0,
                'default_line_ids': [
                    (0, 0, {
                        'lot_id': line.lot_id.id,
                        'product_id': line.product_id.id,
                        'specification': line.specification,
                        'product_uom_qty': line.product_qty,
                        'price_unit': line.price_unit,
                        'local_price_unit_currency_id': line.local_price_unit_currency_id.id,
                        'has_foreign': True if self.purchase_process != 'local_purchase' else False,
                        'foreign_price_unit': line.foreign_price_unit,
                        'foreign_price_unit_currency_id': line.foreign_price_unit_currency_id.id,
                        'foreign_price_subtotal': line.foreign_price_subtotal,
                        'uom_id': line.unit_of_measure.id,
                        'qo_id': self.id,
                        'qo_line_id': line.id,
                    }) for line in self.qo_vender_ids if line.is_award is True
                ]

            }
        }

    def create_noal(self):
        """Generate NOAL with send context
        """
        # if self.rfq_id.procurement_method != 'framework_purchase':
        #     raise ValidationError('You have to choose Framework Purchase in RFQ.')

        # Check if at least one line has is_award = True
        if not any(line.is_award for line in self.qo_vender_ids):
            raise ValidationError(
                _('You cannot create the Award Notification Letter because no line is marked as awarded.'))

        return {
            'type': 'ir.actions.act_window',
            'name': _('Award Notification Letter'),
            'res_model': 'notification.award.letter',
            'target': 'current',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_quotation_order_id': self.id,
                'default_rfq_id': self.rfq_id.id,
                'default_vendor_id': self.vendor_id.id,
                'default_line_ids': [
                    (0, 0, {
                        'lot_id': line.lot_id.id,
                        'product_id': line.product_id.id,
                        'product_uom_qty': line.product_qty,
                        'uom_id': line.unit_of_measure.id,
                        'price_unit': line.price_unit,
                        'currency_id': line.local_price_unit_currency_id.id,
                        'foreign_price_unit': line.foreign_price_unit,
                        'foreign_price_unit_currency_id': line.foreign_price_unit_currency_id.id,
                        'foreign_price_subtotal': line.foreign_price_subtotal,
                    }) for line in self.qo_vender_ids if line.is_award
                ]

            }
        }

    def po_generate(self):
        """Generate Purchase Order with send context """
        # Check framework agreement before create purchase order
        # fa_obj = self.env['framework.agreement'].search([('quotation_order_id.id', '=', self.id)])
        if self.procurement_method == 'framework_purchase':
            raise ValidationError("Create Framework Agreement First.")

        # if not all(l.cs_status == 'done' for l in self.qo_vender_ids):
        #     raise ValidationError("CS is not Approved for all products")

        awarded_lines = self.qo_vender_ids.filtered(lambda line: line.is_award)
        if not awarded_lines:
            raise ValidationError("No awarded lines available to create a Purchase Order.")
        existing_po = self.env['purchase.order'].search([
            ('quotation_order_id', '=', self.id),
            ('state', 'not in', ['cancel'])  # Exclude draft and canceled states
        ], limit=1)

        if existing_po:
            raise ValidationError(
                "A Purchase Order has already been created for this Quotation Order and is not canceled.")

        # Check purchase order and update in Quotation order po count
        for rec in self:
            count = self.count_po_by_qo_id(self.id)
            rec.is_create_po = True if count == 0 else False

        return {
            'type': 'ir.actions.act_window',
            'name': _('Generate Purchase Order'),
            'res_model': 'purchase.order',
            'target': 'current',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_partner_id': self.vendor_id.id,
                'default_partner_ref': self.partner_ref,
                'default_procurement_method': self.rfq_id.procurement_method,
                'default_rfq_id': self.rfq_id.id,
                'default_purchase_process': self.purchase_process,
                'default_local_currency': self.local_currency,
                'default_currency_id': self.foreign_currency_id.id if self.purchase_process == 'foreign_purchase' else self.env.user.company_id.currency_id.id,
                'default_quotation_order_id': self.id,
                'default_purchase_type': self.qo_vender_ids.requisition_line_id.mapped(
                    'requisition_id')[0].purchase_type,
                'default_order_line': [(0, 0, {
                    'lot_id': line.lot_id.id,
                    'requisition_line_id': line.requisition_line_id.id,
                    'product_id': line.product_id.id,
                    # 'specification': line.specification,
                    'product_qty': line.product_qty,
                    'product_uom': line.unit_of_measure.id,
                    'price_unit': line.price_unit if self.purchase_process == 'local_purchase' else line.foreign_price_unit,
                    # 'foreign_currency': line.foreign_price_unit if self.purchase_process == 'local_purchase' else line.price_unit,
                    'foreign_price_subtotal': line.foreign_price_subtotal,
                    'name': line.specification,
                    'quotation_line_id': line.id,

                }) for line in self.qo_vender_ids if line.is_award is True],
            }
        }

    def update_cs(self):
        # Flag to check if all associated CS lines are in 'done' state
        all_cs_done = True

        for qo_line in self.qo_vender_ids:
            # Skip processing lines where cs_status is 'done'
            if qo_line.cs_status == 'done':
                continue  # Skip this line, don't process it further

            cs = self.env['comparative.statement'].search(
                [('rfq_line_id', '=', qo_line.lot_id.id), ('state', '!=', 'cancel')]
            )
            if cs:
                if cs.state != 'done':
                    all_cs_done = False  # At least one CS is not 'done'

                existing_cs_line = self.env['cs.quotation.line'].search(
                    [('vendor_id', '=', self.vendor_id.id), ('cs_id', '=', cs.id)]
                )
                if existing_cs_line:
                    # Update the existing CS line
                    existing_cs_line.write(
                        {
                            'partner_ref': self.partner_ref,
                            'expected_delivery_date': self.expected_delivery_date,
                            'payment_terms': self.payment_terms,
                            'vat_and_ait': qo_line.vat_and_ait,
                            'vendor_specification': qo_line.vendor_specification,
                            'price_unit': qo_line.price_unit,
                            'local_price_unit_currency_id': qo_line.local_price_unit_currency_id.id,
                            'foreign_price_unit': qo_line.foreign_price_unit,
                            'foreign_price_unit_currency_id': qo_line.foreign_price_unit_currency_id.id,
                            'price_subtotal': qo_line.price_subtotal,
                            'foreign_price_subtotal': qo_line.foreign_price_subtotal,
                            'product_qty': qo_line.product_qty,
                            'qo_line': qo_line.id
                        }
                    )
                else:
                    # Add a new quotation line to the existing CS
                    cs.quotation_ids = [
                        (0, 0, {
                            'vendor_id': self.vendor_id.id,
                            'partner_ref': self.partner_ref,
                            'expected_delivery_date': self.expected_delivery_date,
                            'payment_terms': self.payment_terms,
                            'vat_and_ait': qo_line.vat_and_ait,
                            'vendor_specification': qo_line.vendor_specification,
                            'price_unit': qo_line.price_unit,
                            'local_price_unit_currency_id': qo_line.local_price_unit_currency_id.id,
                            'foreign_price_unit': qo_line.foreign_price_unit,
                            'foreign_price_unit_currency_id': qo_line.foreign_price_unit_currency_id.id,
                            'price_subtotal': qo_line.price_subtotal,
                            'foreign_price_subtotal': qo_line.foreign_price_subtotal,
                            'product_qty': qo_line.product_qty,
                            'qo_line': qo_line.id
                        })
                    ]
                cs.update_position()
            else:
                # Create a new comparative statement
                quotation_lines = [
                    (0, 0, {
                        'vendor_id': self.vendor_id.id,
                        'partner_ref': self.partner_ref,
                        'expected_delivery_date': self.expected_delivery_date,
                        'payment_terms': self.payment_terms,
                        'vat_and_ait': qo_line.vat_and_ait,
                        'vendor_specification': qo_line.vendor_specification,
                        'price_unit': qo_line.price_unit,
                        'local_price_unit_currency_id': qo_line.local_price_unit_currency_id.id,
                        'foreign_price_unit': qo_line.foreign_price_unit,
                        'foreign_price_unit_currency_id': qo_line.foreign_price_unit_currency_id.id,
                        'price_subtotal': qo_line.price_subtotal,
                        'foreign_price_subtotal': qo_line.foreign_price_subtotal,
                        'product_qty': qo_line.product_qty,
                        'qo_line': qo_line.id
                    })
                ]
                cs_vals = {
                    'request_by_id': self.env.user.id,
                    'product_id': qo_line.product_id.id,
                    'specification': qo_line.specification,
                    'product_qty': qo_line.product_qty,
                    'quotation_ids': quotation_lines,
                    'rfq_id': qo_line.rfq_id.id,
                    'rfq_line_id': qo_line.lot_id.id,
                }
                new_cs = self.env['comparative.statement'].create(cs_vals)
                new_cs.update_position()
                all_cs_done = False  # Newly created CS is not 'done'

        # Raise validation error if all CS lines are 'done'
        if all_cs_done:
            raise ValidationError(_('All comparative statements are already approved. Cannot update.'))

        # Set the `need_update` flag to False after successful update
        self.need_update = False
