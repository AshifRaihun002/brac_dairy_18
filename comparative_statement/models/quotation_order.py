from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import ValidationError, UserError
from num2words import num2words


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
    quotation_id = fields.Many2one('quotation.order', string='Quotation Order')


class TenderSubmissionCriteria(models.Model):
    _name = 'quotation.tender.submission.criteria'
    _description = 'Quotation Tender Submission Criteria'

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
    quotation_id = fields.Many2one('quotation.order', string='Quotation Order')


class QuotationOrder(models.Model):
    _name = 'quotation.order'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'analytic.mixin']
    _description = 'Quotation Order'
    _order = 'id desc'

    name = fields.Char(string='Reference', copy=False, tracking=True, default='New')
    partner_ref = fields.Char(string='Vendor Reference')
    rfq_id = fields.Many2one('request.for.quotation', string='Request For Quotation')
    procurement_method = fields.Selection(related='rfq_id.procurement_method', store=True)
    expected_delivery_days = fields.Integer(string='Expected Delivery Days', tracking=True)
    payment_terms = fields.Selection([('bank', 'Bank'), ('cash', 'Cash')], string='Payment Terms', default='bank')
    position = fields.Char(string='Position', tracking=True)
    cs_id = fields.Many2one('comparative.statement', string='CS', copy=False)
    qo_vender_ids = fields.One2many(
        'quotation.line', 'cs_quotation_order_ids', string='Quotation Order Vendor', copy=True
    )
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, tracking=True)
    quotation_date = fields.Date(string="Quotation Date")
    state = fields.Selection([
        ('draft', 'Pending For Approval'),
        ('confirm', 'Pending For Technical Evaluation'),
        ('technical_evaluation', "Pending For Negotiation"),
        ('done', "Negotiated"),
        ('cancel', 'Rejected'),
    ], default='draft', string='State', tracking=True)
    price_history_ids = fields.One2many('price.history', 'qo_id', string='Price History')
    evaluation_criteria_ids = fields.One2many('quotation.evaluation.criteria', 'quotation_id')
    tender_submission_criteria_ids = fields.One2many('quotation.tender.submission.criteria', 'quotation_id',
                                                     string='Quotation Submisition Criteria', )
    po_count = fields.Integer(string='Purchase Order count', default=0, compute='compute_po_count')
    is_create_po = fields.Boolean(string="Create Purchase Order", compute='compute_po_count')
    need_update = fields.Boolean(string='CS Need update', default=True)
    purchase_process = fields.Selection(
        [
            ('local_purchase', 'Local'),
            ('foreign_purchase', 'Foreign')
        ], string='Currency Type', default='local_purchase', required=True
    )
    # is_foreign = fields.Boolean(string='Foreign Purchase/Vendor', default=False, tracking=True)
    local_currency = fields.Float(string="Conversion Rate", default=1.0, tracking=True)
    local_currency_id = fields.Many2one(
        'res.currency', string='Local Currency', default=lambda self: self.env.company.currency_id, tracking=True
    )
    foreign_currency_id = fields.Many2one('res.currency', string='Foreign Currency', tracking=True)
    technical_partner_id = fields.Many2one('hr.employee', string='Techinacal Evulation Member')
    noal_count = fields.Integer(string='NOAL Count', default=0, compute='compute_noal_count')
    all_line_done = fields.Boolean(string="All Lines Done", compute="_compute_all_line_done", store=True)
    is_late_submission = fields.Boolean(string='Late Submission', default=False)
    late_submission_date = fields.Datetime(string='Late Submission Date')
    late_submission_reason = fields.Text(string='Reason for Late Submission')
    submitted_by_user_id = fields.Many2one('res.users', string='Submitted By')
    submission_timestamp = fields.Datetime(string='Submission Time')
    vendor_id = fields.Many2one(
        'res.partner', string='Vendor', required=True, tracking=True, domain="[('id', 'in', available_vendor_ids)]"
    )
    available_vendor_ids = fields.Many2many(
        'res.partner', string='Available Vendors', compute='_compute_available_vendors'
    )
    price_total_without_additional_cost = fields.Float(string='Subtotal', compute='_compute_price', store=True)
    additional_cost = fields.Float(string='Additional Cost', compute='_compute_price', store=True)
    price_total = fields.Float(string='Total Price', compute='_compute_price', store=True)
    cs_position = fields.Char(string='CS Position', compute='compute_qo_update_position')
    is_advance_payment = fields.Boolean(string='Advance Payment', default=False)
    advance_type = fields.Selection([('fix_amount', 'Fix Amount'), ('percentage', 'Percentage')], default='fix_amount',
                                    string='Advance Type')
    advance_percentage = fields.Float(string='Advance Percentage', default=0.0)
    advance_amount = fields.Float(string='Advance Amount', default=1.0, compute='onchange_is_advance_payment',
                                  store=True)
    reject_reason = fields.Text(string='Reject Reason')
    make_draft_reson = fields.Text(string='Make Draft Qotation Reason')
    foreign_price_total = fields.Float(string='Foreign Total', compute='_compute_foreign_price_total',currency_field="currency_id",)
    is_awarded = fields.Boolean(string="Awarded", compute='_compute_award_status', store=True)
    award_status = fields.Selection([
        ('not_awarded', 'Not Awarded'),
        ('partially_awarded', 'Partially Awarded'),
        ('fully_awarded', 'Fully Awarded')
    ], string='Award Status', compute='_compute_award_status', store=True)

    lc_payment_term_id = fields.Many2one(
        'lc.payment.term',
        string='LC Payment Term',
        tracking=True
    )

    @api.depends('qo_vender_ids.is_award')
    def _compute_award_status(self):
        for record in self:
            if not record.qo_vender_ids:
                record.is_awarded = False
                record.award_status = 'not_awarded'
            else:
                awarded_lines = record.qo_vender_ids.filtered(lambda line: line.is_award == True)
                total_lines = len(record.qo_vender_ids)
                awarded_count = len(awarded_lines)

                # Set is_awarded (True if at least one line is awarded)
                record.is_awarded = awarded_count > 0

                # Set award status
                if awarded_count == 0:
                    record.award_status = 'not_awarded'
                elif awarded_count == total_lines:
                    record.award_status = 'fully_awarded'
                else:
                    record.award_status = 'partially_awarded'

    def set_to_draft(self):
        if self.state == 'done':
            self.write({'state': 'confirm'})

    def action_reject(self):
        """Open Reject Wizard to get reason"""
        return {
            'name': _('Reject Record'),
            'type': 'ir.actions.act_window',
            'res_model': 'qo.archive.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id},
        }

    def action_ser_to_draft(self):
        """Open Reject Wizard to get reason"""
        return {
            'name': _('Set TO Draft Record'),
            'type': 'ir.actions.act_window',
            'res_model': 'qo.make.draft.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id},
        }

    @api.onchange('purchase_process')
    def onchange_purchase_process(self):
        for rec in self:
            if rec.purchase_process == 'local_purchase':
                continue
            for line in rec.qo_vender_ids:
                line.vat_and_ait = 'excluding_vat_tax'

    @api.depends('is_advance_payment', 'advance_percentage', 'advance_type', 'price_total')
    def onchange_is_advance_payment(self):
        for rec in self:
            if not rec.is_advance_payment:
                rec.advance_amount = 0.0
                continue
            if rec.is_advance_payment and not rec.advance_type:
                raise ValidationError(_("Please select Advance Type."))
            if rec.advance_type != 'percentage':
                rec.advance_percentage = 0.0
                continue
            try:
                advance_amount = (rec.advance_percentage * rec.price_total) / 100
                rec.advance_amount = advance_amount
            except ZeroDivisionError:
                rec.advance_amount = 0.0

    @api.depends('cs_id.quotation_order_ids')
    def compute_qo_update_position(self):
        """Quotation Order position update based on cs_id.quotation_order_ids"""
        for rec in self:
            if rec.cs_id and rec.cs_id.quotation_order_ids:
                qo_ids = rec.cs_id.quotation_order_ids
                if not qo_ids:
                    continue
                sorted_qo = sorted(qo_ids, key=lambda x: x.price_total)
                for index, qo in enumerate(sorted_qo):
                    cs_position = num2words(index + 1, to='ordinal_num')
                    qo.write({'cs_position': cs_position})
            else:
                rec.cs_position = ''

    @api.depends(
        'qo_vender_ids', 'qo_vender_ids.product_qty',
        'qo_vender_ids.price_unit', 'qo_vender_ids.price_subtotal',
        'qo_vender_ids.is_addition_cost'
    )
    def _compute_price(self):
        for rec in self:
            price_total_without_additional_cost = sum(
                rec.qo_vender_ids.filtered(lambda x: not x.is_addition_cost).mapped('price_subtotal'))
            rec.price_total_without_additional_cost = price_total_without_additional_cost
            additional_cost = sum(rec.qo_vender_ids.filtered(lambda x: x.is_addition_cost).mapped('price_subtotal'))
            rec.additional_cost = additional_cost
            rec.price_total = price_total_without_additional_cost + additional_cost

    @api.depends('qo_vender_ids', 'qo_vender_ids.product_qty',
                 'qo_vender_ids.foreign_price_unit',
                 'qo_vender_ids.foreign_price_subtotal')
    def _compute_foreign_price_total(self):
        for rec in self:
            total = 0.0
            for line in rec.qo_vender_ids:
                total += line.foreign_price_subtotal

            rec.foreign_price_total = total

            if rec.foreign_currency_id:
                currency_name = rec.foreign_currency_id.name
                rec._fields['foreign_price_total'].string = f"Foreign Total ({currency_name})"
            else:
                rec._fields['foreign_price_total'].string = "Foreign Total"

    def action_additional_cost(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Additional Cost',
            'view_mode': 'form',
            'target': 'new',
            'res_model': 'addition.cost',
            'context': {
                'default_qo_id': self.id
            }
        }

    @api.depends('rfq_id')
    def _compute_available_vendors(self):
        for record in self:
            if record.rfq_id:
                created_vendor_ids = record.rfq_id.quotation_order_ids.filtered(lambda x: x.state != 'cancel').mapped(
                    'vendor_id').ids
                vendor_ids = record.rfq_id.vendor_assignment_ids.mapped('vendor_id').ids
                # Remove already created vendors
                available_vendor_ids = list(set(vendor_ids) - set(created_vendor_ids))

                record.available_vendor_ids = [(6, 0, available_vendor_ids)]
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

    @api.model_create_multi
    def create(self, vals_list):
        # Process vals_list before creating records
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('quotation.order') or 'New'
        # Create the records
        quotation_orders = super(QuotationOrder, self).create(vals_list)

        # Handle late submissions after creation
        for order in quotation_orders:
            is_late_submission = False
            late_submission_date = False

            # ✅ Purely check based on quotation_date vs create_date
            if order.quotation_date and order.create_date:
                create_date = fields.Datetime.to_datetime(order.create_date).date()
                quotation_deadline = order.rfq_id.tender_submission_date
                quotation_date = order.quotation_date

                if quotation_date > quotation_deadline:
                    is_late_submission = True
                    late_submission_date = order.create_date

            if is_late_submission and order.rfq_id and order.vendor_id:
                # Create late submission log
                self.env['late.quotation.submission.log'].create({
                    'rfq_id': order.rfq_id.id,
                    'quotation_order_id': order.id,
                    'vendor_id': order.vendor_id.id,
                    'submission_deadline': order.rfq_id.tender_submission_date,
                    'actual_submission_date': order.quotation_date,
                    'submitted_by_user_id': self.env.user.id,
                    'reason': 'Submitted after quotation date'
                })
                order.write({
                    'is_late_submission': True,
                    'late_submission_date': late_submission_date
                })

        return quotation_orders

    @api.constrains('vendor_id', 'rfq_id', 'qo_vender_ids')
    def _check_duplicate_vendor_product_rfq(self):
        for record in self:
            for line in record.qo_vender_ids:
                # Search for an existing quotation with the same vendor, product, rfq, and rfq line
                existing_quotation = self.env['quotation.order'].search([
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
            if record.state != 'draft':
                raise ValidationError("Only draft records can be Approve.")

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

    def action_technical_evaluation(self):
        for record in self:
            if record.state != 'confirm':
                raise UserError("Only confirmed records can proceed to technical evaluation.")

            if record.state == 'cancel':
                raise UserError("Cannot process a canceled record.")

            user = self.env.user
            allowed_group = user.has_group('base.group_erp_manager')

            user_employee = user.employee_id

            if not allowed_group and (not record.technical_partner_id or record.technical_partner_id != user_employee):
                raise UserError("Only the assigned Technical Evaluation Member or an ERP Manager can approve this.")
            record.state = 'technical_evaluation'

    def action_approved(self):
        for record in self:
            for qo_line in record.qo_vender_ids:
                if qo_line.is_addition_cost:
                    # ignore addition cost lines
                    continue

                # check if that line has price history
                price_history_id = self.env['price.history'].search([('qo_line_id', '=', qo_line.id)])
                if not price_history_id:
                    raise ValidationError(_(
                        "You cannot approve this record because quotation line '%s' has no Price Negotiation history."
                    ) % qo_line.display_name)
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
            css = self.env['comparative.statement'].search(
                [('rfq_line_id', '=', qo_line.lot_id.id), ('state', '!=', 'cancel')]
            )
            if any(cs.state == 'done' for cs in css) and not qo_line.is_addition_cost:
                # Collect non-negotiable product names for validation
                non_negotiable_products.append(qo_line.product_id.name)
            elif qo_line.is_addition_cost:
                continue
            else:
                # Add negotiable lines to context
                negotiable_lines.append(qo_line.id)
                negotiable_lines_status[qo_line.id] = css[:1].state if css else 'not_available'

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
                'negotiable_lines_status': negotiable_lines_status,  # Pass negotiable line IDs to the wizard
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
                'default_concern_dept': self.rfq_id.concern_dept.id,
                'default_vendor_name': self.vendor_id.id,
                'default_has_foreign': True if self.purchase_process != 'local_purchase' else False,
                'default_local_currency': self.local_currency if self.purchase_process != 'local_purchase' else 0.0,
                'default_line_ids': [
                    (0, 0, {
                        'lot_id': line.lot_id.id,
                        'product_id': line.product_id.id,
                        'specification': line.specification,
                        'product_uom_qty': line.approve_qty,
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
        if self.procurement_method == 'framework_purchase':
            raise ValidationError("Create Framework Agreement First.")

        awarded_lines = self.qo_vender_ids.filtered(lambda line: line.is_award or line.is_addition_cost)
        if not awarded_lines:
            raise ValidationError("No awarded lines available to create a Purchase Order.")
        existing_po = self.env['purchase.order'].sudo().search([
            ('quotation_order_id', '=', self.id), ('state', 'not in', ['done', 'cancel'])
        ], limit=1)

        lines_with_remaining_qty = [
            line for line in self.qo_vender_ids
            if (line.approve_qty - line.total_po_qty) > 0
        ]

        if not lines_with_remaining_qty:
            raise ValidationError(
                _("A Purchase Order cannot be created because all awarded product quantities have already been fully ordered.")
            )

        # if existing_po:
        #     raise ValidationError(_(
        #         "A Purchase Order (%s) has already been created for this Quotation Order "
        #         "and is not yet received or canceled."
        #     ) % existing_po.name)

        # Check purchase order and update in Quotation order po count
        for rec in self:
            count = self.count_po_by_qo_id(self.id)
            rec.is_create_po = True if count == 0 else False

        if not any(line.is_award for line in self.qo_vender_ids):
            raise ValidationError("No awarded lines available to create a Purchase Order.")

        purchase_type = self.qo_vender_ids.requisition_line_id.mapped('requisition_id')
        delivery_days = self.expected_delivery_days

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
                'default_delivery_days': delivery_days,
                'default_purchase_process': self.purchase_process,
                'default_local_currency': self.local_currency,
                'default_currency_id': self.foreign_currency_id.id if self.purchase_process == 'foreign_purchase' else self.env.user.company_id.currency_id.id,
                'default_quotation_order_id': self.id,
                'default_purchase_type': purchase_type[0].purchase_type if len(
                    purchase_type) > 0 else self.rfq_id.purchase_type,
                'default_concern_dept': self.rfq_id.concern_dept.id if self.rfq_id.concern_dept else False,
                'default_is_advance_payment': True if self.is_advance_payment else False,
                'default_advance_type': 'fix_amount' if self.is_advance_payment and self.advance_type == 'fix_amount' else 'percentage',
                'default_advance_percentage': self.advance_percentage if self.is_advance_payment and self.advance_type == 'percentage' else 0.0,
                'default_advance_amount': self.advance_amount if self.is_advance_payment else 0.0,
                'default_order_line': [(0, 0, {
                    'lot_id': line.lot_id.id,
                    'is_addition_cost': line.is_addition_cost if line.is_addition_cost else False,
                    'requisition_line_id': line.requisition_line_id.id,
                    'product_id': line.product_id.id,
                    'product_qty': line.approve_qty - line.total_po_qty,
                    'product_uom': line.unit_of_measure.id,
                    'price_unit': line.price_unit if self.purchase_process == 'local_purchase' else line.foreign_price_unit,
                    'vat_and_ait': line.vat_and_ait,
                    # 'foreign_price_subtotal': line.foreign_price_subtotal,
                    'name': line.specification,
                    'quotation_line_id': line.id,
                }) for line in self.qo_vender_ids if line.is_award or line.is_addition_cost],
            }
        }

    def update_cs(self):
        """
        Update or create Comparative Statement lines for this quotation.
        Called from Quotation Order or Quotation Line.
        """
        for record in self:
            rfq = record.rfq_id
            cs = rfq.cs_ids
            # if no CS yet, create it
            if not cs:
                cs = self.env['comparative.statement'].sudo().create({
                    'rfq_id': rfq.id, 'request_by_id': self.env.user.id,
                    'concern_dept': rfq.concern_dept.id,
                    'purchase_type': rfq.purchase_type,
                })
            cs_lines = []
            # prepare cs lines
            cs_lines.extend((0, 0, {
                'vendor_id': qo_line.qo_partner_id.id,
                'partner_ref': record.partner_ref,
                'rfq_id': rfq.id,
                'rfq_line_id': qo_line.lot_id.id,
                'expected_delivery_days': record.expected_delivery_days,
                'payment_terms': record.payment_terms,
                'vat_and_ait': qo_line.vat_and_ait,
                'vendor_specification': qo_line.vendor_specification,
                'price_unit': qo_line.price_unit,
                'local_price_unit_currency_id': qo_line.local_price_unit_currency_id.id,
                'foreign_price_unit': qo_line.foreign_price_unit,
                'foreign_price_unit_currency_id': qo_line.foreign_price_unit_currency_id.id,
                'price_subtotal': qo_line.price_subtotal,
                'foreign_price_subtotal': qo_line.foreign_price_subtotal,
                'product_qty': qo_line.product_qty,
                'qo_line': qo_line.id,
                'remark': qo_line.remark,
            }) for qo_line in record.qo_vender_ids)

            if cs:
                # update cs lines
                cs[0].sudo().write({'quotation_ids': cs_lines})
            else:
                # create cs lines
                cs = self.env['comparative.statement'].sudo().create({
                    'rfq_id': rfq.id, 'quotation_ids': cs_lines,
                    'concern_dept': rfq.concern_dept,
                    'purchase_type': rfq.purchase_type,
                })
            cs.update_position()
            record.cs_id = cs.id
            record.need_update = False


class QOLine(models.Model):
    _name = 'quotation.line'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Quotation Order Vendor'

    lot_number = fields.Char(string='Lot Number')
    lot_id = fields.Many2one('request.for.quotation.line', string='RFQ LOT')
    rfq_line_ids = fields.Binary(compute='compute_rfq_lines')
    product_id = fields.Many2one('product.product', string='Product')
    specification = fields.Text(string='Specification')
    vendor_specification = fields.Text(string='Vendor Specification')
    product_qty = fields.Float(string='Quantity', )
    approve_qty = fields.Float(string='Approved Quantity')
    unit_of_measure = fields.Many2one('uom.uom', string='Unit of Measure')
    price_unit = fields.Float(string='Unit Price', tracking=True)
    local_price_unit_currency_id = fields.Many2one('res.currency', string='Local Currency',
                                                   default=lambda self: self.env.company.currency_id, tracking=True)
    foreign_price_unit = fields.Float(string='Foreign Unit Price', tracking=True)
    foreign_price_unit_currency_id = fields.Many2one('res.currency', string='Foreign Currency', tracking=True)
    vat_and_ait = fields.Selection(
        [
            ('including_vat_tax', 'Including VAT and Tax'),
            ('excluding_vat_tax', 'Excluding VAT and Tax'),
            ('vat_exclude_tax_include', 'VAT Exclude Tax Included'),
            ('vat_exempted_tax_include', 'VAT Exempted Tax Included'),
            ('vat_include_tax_exempted', 'VAT Included Tax Exempted')
        ], default='vat_include_tax_exempted', string='VAT & TAX'
    )
    price_subtotal = fields.Float(string='Subtotal', compute='onchange_price_subtotal')
    foreign_price_subtotal = fields.Float(string='Foreign Subtotal', default=0.0, tracking=True)
    price_with_tax = fields.Float(string='Price with Tax', default=0.0, tracking=True)
    cs_quotation_order_ids = fields.Many2one('quotation.order', string='Quotation Order')
    qo_partner_id = fields.Many2one('res.partner', related='cs_quotation_order_ids.vendor_id', string="QO Vendor")
    rfq_id = fields.Many2one('request.for.quotation', related='cs_quotation_order_ids.rfq_id')
    requisition_line_id = fields.Many2one('brac.purchase.requisition.line')
    status = fields.Selection(
        [
            ('responsive', 'Responsive'), ('non_responsive', "Non-Responsive")
        ], compute='_compute_status', string='Status', store=True
    )
    cs_status = fields.Selection(
        [
            ('draft', "Draft"), ('approval_pending', "Approval Pending"), ('done', "Approved"), ('cancel', "Rejected"),
        ], string='CS Status', compute='_compute_cs_status'
    )
    is_award = fields.Boolean(string="Awarded", default=False)
    is_addition_cost = fields.Boolean(string="Is Addition Service", default=False)
    remark = fields.Text(string="Remark")
    approve_note = fields.Text(string="Approve Note")
    purchase_order_line_ids = fields.One2many('purchase.order.line', 'quotation_line_id')
    total_po_qty = fields.Float(string='PO Quantity', compute='compute_total_po_qty', store=False)
    foreign_currency_id = fields.Many2one(
        'res.currency',
        string='Foreign Currency',
        compute='_compute_foreign_currency_id',
        store=True,
        tracking=True
    )

    @api.depends('cs_quotation_order_ids.foreign_currency_id')
    def _compute_foreign_currency_id(self):
        for record in self:
            if record.cs_quotation_order_ids and record.cs_quotation_order_ids.foreign_currency_id:
                record.foreign_currency_id = record.cs_quotation_order_ids.foreign_currency_id
            else:
                record.foreign_currency_id = False

    @api.depends('purchase_order_line_ids.product_qty', 'purchase_order_line_ids.order_id.state')
    def compute_total_po_qty(self):
        for rec in self:
            rec.total_po_qty = sum(
                line.product_qty for line in rec.purchase_order_line_ids if line.order_id.state != 'cancel')

    def cs_vendor_awarded(self):
        # assume all self belong to same CS
        cs_obj = self.env['comparative.statement'].sudo().search([
            ('rfq_id', '=', self[0].rfq_id.id)
        ], limit=1)

        if cs_obj:
            new_lines = []
            for rec in self:
                rec.is_award = True
                new_lines.append((0, 0, {
                    'qo_id': rec.cs_quotation_order_ids.id,
                    'qo_line_id': rec.id,
                    'cs_id': cs_obj.id,
                    'product_id': rec.product_id.id,
                    'qty': rec.approve_qty,
                    'unit_price': rec.price_unit,
                    'selected_vendor_id': rec.qo_partner_id.id,
                    'approve_note': rec.approve_note,
                }))
            cs_obj.write({'awarded_history_ids': new_lines})

    def qo_vendor_choose(self):
        for rec in self:
            if rec.approve_qty <= 0:
                raise ValidationError(_("Approved Quantity must be greater than 0."))
            rec.write({'is_award': True})
            self.cs_vendor_awarded()

    def qo_vendor_deselect(self):
        for rec in self:
            rec.write({'is_award': False})
            cs_obj = self.env['comparative.statement'].sudo().search([
                ('rfq_id', '=', rec.rfq_id.id)
            ], limit=1)

            if cs_obj:
                awarded_lines = cs_obj.awarded_history_ids.filtered(lambda l: l.qo_line_id.id == rec.id)

                if awarded_lines:
                    awarded_lines.unlink()
            # self.cs_vendor_awarded()

    # @api.onchange('approve_qty', 'is_award')
    def _check_quantity_for_award(self):
        """Check approve_qty is greater than product_qty specific product wise"""
        for rec in self:
            quotation_line_ids = self.env[self._name].sudo().search(
                [('rfq_id', '=', rec.rfq_id.id), ('product_id', '=', rec.product_id.id)]
            )
            if not quotation_line_ids:
                raise ValidationError(_("No quotation lines found for this product."))
            self.cs_vendor_awarded()
            rec.write({'is_award': False})

    @api.constrains('price_unit')
    def _check_price(self):
        for rec in self:
            if rec.price_unit <= 0:
                raise ValidationError(_('Price must be greater than 0.'))

    def _compute_cs_status(self):
        for rec in self:
            cs_line = self.env['cs.line'].search([('qo_line', '=', rec.id), ('cs_id.state', '!=', 'cancel')], limit=1)
            if cs_line:
                rec.cs_status = cs_line.cs_id.state
            else:
                rec.cs_status = None

    def _compute_status(self):
        for rec in self:
            cs_line = self.env['cs.line'].search([('qo_line', '=', rec.id), ('cs_id.state', '!=', 'cancel')])
            for line in cs_line:
                rec.status = line.vendor_status

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.lot_id.lot_number} - {rec.product_id.name}" if rec.lot_id.lot_number else f"{rec.product_id.name}"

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
