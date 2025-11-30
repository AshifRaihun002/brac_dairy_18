import re
from urllib import parse
from datetime import datetime, timedelta, date
from markupsafe import Markup
from odoo.api import readonly
from odoo.http import request
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
from odoo.exceptions import UserError, AccessError

from ..utils import utils
import base64


class RequestForQuotationLine(models.Model):
    _name = 'request.for.quotation.line'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'analytic.mixin']
    _description = 'Request For Quotation Line'
    _rec_name = 'lot_number'

    rfq_id = fields.Many2one(
        comodel_name='request.for.quotation', string="RFQ Reference",
        required=True, ondelete='cascade', index=True, copy=False
    )
    lot_number = fields.Char(string='Lot Number', readonly=False, store=True)
    pp_id = fields.Many2one(comodel_name='procurement.process', string='Procurement Pprocess')
    pp_line_id = fields.Many2one(comodel_name='procurement.process.line', string='Procurement Pprocess Line')
    product_id = fields.Many2one(comodel_name='product.product', string='Product', required=True, ondelete='restrict')
    product_uom_qty = fields.Float(string='Quantity', required=True, tracking=True)
    selected_qty = fields.Float(string='Selected Quantity', compute='compute_selected_qty', store=True)
    remaining_qty = fields.Float(string='Remaining Quantity', compute='_compute_remaining_qty', store=True)
    price_unit = fields.Float(string='Unit Price')
    uom_id = fields.Many2one(comodel_name='uom.uom', string='Unit of Measure', store=True)
    subtotal = fields.Float(
        string='Subtotal',
        compute='_compute_subtotal',
        store=True
    )
    remarks = fields.Text(translate=True)
    specification = fields.Text(string='Specification')
    requisition_id = fields.Many2one(comodel_name='brac.purchase.requisition', string='Purchase Requisition')
    requisition_line_id = fields.Many2one(comodel_name='brac.purchase.requisition.line', string='Requisition Lines')
    state = fields.Selection(related='rfq_id.state', string='State')
    deliver_schedule_ids = fields.One2many(
        comodel_name='request.for.quotation.delivery.schedule', inverse_name='rfq_line_id', string='Delivery schedule'
    )
    lead_time = fields.Integer(string="Lead Time (Days)")

    can_edit_specification = fields.Boolean(
        string="Can Edit Specification",
        compute='_compute_can_edit_specification',
        store=False
    )

    @api.depends('rfq_id.state', 'rfq_id.procurement_id')
    def _compute_can_edit_specification(self):
        for line in self:
            # Check if user has the specific group
            has_special_group = self.env.user.has_group('brac_procurement.group_rfq_line_edit_ho')

            has_base_group = self.env.user.has_group('brac_procurement.group_rfq_request')

            # Check if procurement_id exists
            procurement_exists = bool(line.rfq_id.procurement_id)

            # Check RFQ state conditions
            state_ok = line.rfq_id.state not in ('done', 'close', 'cancel')

            if procurement_exists:
                line.can_edit_specification = has_special_group and state_ok
            else:
                line.can_edit_specification = has_base_group and state_ok

    @api.depends('pp_line_id', 'price_unit', 'product_uom_qty')
    def _compute_subtotal(self):
        """Compute subtotal based on condition"""
        for line in self:
            if line.pp_line_id:
                line.subtotal = line.subtotal
            else:
                line.subtotal = line.price_unit * line.product_uom_qty

    @api.onchange('product_id')
    def _onchange_product_id(self):
        """
        Auto-populate specification and UOM when product is selected
        """
        for record in self:
            if record.product_id:
                # Auto-populate specification from product description or name
                record.specification = record.product_id.description_purchase or record.product_id.description or record.product_id.name

                # Auto-populate UOM from product
                record.uom_id = record.product_id.uom_id
            else:
                # Clear fields if no product is selected
                record.specification = False
                record.uom_id = False


    @api.depends('deliver_schedule_ids', 'deliver_schedule_ids.delivery_qty', 'rfq_id.copy_from_requisition')
    def compute_selected_qty(self):
        for rec in self:
            rec.selected_qty = sum(line.delivery_qty for line in rec.deliver_schedule_ids)

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.lot_number} - {rec.product_id.name}" if rec.lot_number else rec.rfq_id.name

    @api.depends('product_uom_qty', 'selected_qty')
    def _compute_remaining_qty(self):
        for line in self:
            line.remaining_qty = line.product_uom_qty - line.selected_qty

    def delivery_schedule_wizard(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Delivery Schedule'),
            'res_model': 'rfq.delivery.schedule.wizard',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_rfq_line': self.id,
                'default_rfq_id': self.rfq_id.id,
                'default_product_id': self.product_id.id,  # Adjust if needed
                'default_uom_id': self.uom_id.id,
                'default_original_qty': self.product_uom_qty,  # Adjust if needed
                'default_selected_qty': self.selected_qty,
                'default_delivery_qty': self.remaining_qty,  # Adjust if needed
            },
        }


class RequestForQuotationDeliverySchedule(models.Model):
    _name = 'request.for.quotation.delivery.schedule'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'analytic.mixin']
    _description = 'Request For Quotation Delivery Schedule'

    rfq_id = fields.Many2one(
        comodel_name='request.for.quotation', string="RFQ Reference", required=True, index=True, copy=False
    )
    rfq_line_id = fields.Many2one('request.for.quotation.line', string='Request For Quotation Line')
    product_id = fields.Many2one('product.product', string='Product', required=True, ondelete='restrict')
    assign_person = fields.Many2one('hr.employee', string='Assigned Person', required=False, ondelete='restrict')
    outside_person = fields.Text(string='Assigned Person Outside', tracking=True)
    assigned_date = fields.Datetime(string='Assigned Date')
    accepted_date = fields.Datetime(string='Accepted Date')
    delivery_qty = fields.Float(string='Delivery Quantity', required=True)
    receive_date = fields.Datetime(string='Delivery Date', required=True)
    delivery_place = fields.Many2one('stock.warehouse', string='Delivery Location', auto_join=True)
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', store=True)
    remarks = fields.Text(string='Remarks', )

    @api.constrains('product_id', 'delivery_qty')
    def _check_product_and_qty(self):
        for schedule in self:
            rfq_line = self.env['request.for.quotation.line'].search([
                ('rfq_id', '=', schedule.rfq_id.id),
                ('product_id', '=', schedule.product_id.id)
            ], limit=1)
            if not rfq_line:
                raise ValidationError(_('The product %s is not listed in the RFQ lines.') % schedule.product_id.name)
            if schedule.delivery_qty > rfq_line.product_uom_qty:
                raise ValidationError(_(
                    'The delivery quantity (%s) for product %s exceeds the available quantity (%s) in the RFQ line.'
                ) % (schedule.delivery_qty, schedule.product_id.name, rfq_line.product_uom_qty))


class RequestForQuotation(models.Model):
    _name = 'request.for.quotation'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'analytic.mixin', 'log.history.mixin']
    _description = 'Request For Quotation'
    _order = "name desc"

    name = fields.Char(string='Reference', tracking=True, default='/')
    lot_number = fields.Char(string='Lot Number')
    initiator = fields.Many2one(
        'res.users', string='Initiator', default=lambda self: self.env.user, auto_join=True, readonly=True
    )
    purchase_type = fields.Selection(
        [
            ('local', 'Local Purchase'),
            ('central', 'HO'),
            ('factory', 'Factory'),
        ],
        string='Purchase Type',
        default='central',
        required=True
    )
    concern_dept = fields.Many2one('hr.department', string='Concern Department', readonly=False,
                                   domain="[('is_procurement', '=', True)]")
    department_name = fields.Many2one(
        'hr.department', string='Requesting Department', tracking=True,
    )

    requisition_date = fields.Date(string='Reqeust For Quotation Date', required=True, help='Requisition Date.', default=lambda self: fields.Date.today())

    req_ids = fields.Many2many('brac.purchase.requisition', string='Purchase Requisition', readonly=True)

    state = fields.Selection(
        [
            ('draft', "Draft"),
            ('approval_pending', "Approval Pending"),
            ('done', "Approved"),
            ('closed', 'Closed'),
            ('cancel', "Cancel"),
        ], default='draft', string="State", tracking=True, required=True, readonly=True
    )
    procurement_method = fields.Selection(
        [
            ('quotation_method', 'Quotation Method'),
            ('framework_purchase', 'Framework Purchase'),
            ('direct_purchase', 'Direct Purchase'),
            ('ltm', 'LTM'),
            ('dp-ss', 'DP-SS'),
            ('otm', 'OTM'),
        ], string='Procurement Method', tracking=True, required=True, default='quotation_method'
    )
    remarks = fields.Text(translate=True)
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        domain=lambda self: [('id', '=', self.env.company.id)],
        tracking=True
    )
    res_person = fields.Many2one('hr.employee', string="Responsible Person", compute='_comp_res_person')
    vendor_assignment_ids = fields.One2many(
        comodel_name='rfq.vendor.assignment',
        inverse_name='rfq_id',
        string="Assigned Vendors",
        copy=False,
        auto_join=True
    )

    line_ids = fields.One2many(
        comodel_name='request.for.quotation.line', inverse_name='rfq_id', string="RFQ Line",
        copy=True, auto_join=True, tracking=True
    )
    tender_committee_id = fields.One2many(
        comodel_name='tender.committee.formation', inverse_name='rfq_id', string="Tender Committee Formation",
        copy=False, auto_join=True, tracking=True
    )
    technical_partner_id = fields.Many2one('hr.employee',string='Technical Evaluation Member')

    delivery_schedule_ids = fields.One2many(
        comodel_name='request.for.quotation.delivery.schedule', inverse_name='rfq_id',
        string="Delivery Schedules", copy=True, auto_join=True
    )
    # rfq_approval_history_ids = fields.One2many(
    #     comodel_name='rfq.approval.history', inverse_name='rfq_id', string="Approval History", copy=True, auto_join=True
    # )
    rfq_approval_history_ids = fields.One2many(
        'approval.history', 'res_id', string="Approval History",
        domain=lambda self: [('res_model', '=', self._name), ('company_id', '=', self.company_id.id)],
    )
    additional_evaluation_criteria_ids = fields.One2many(
        'rfq.additional.evaluation.criteria', 'rfq_id', string='Additional Evaluation Criteria'
    )
    default_tender_criteria_ids = fields.Many2many(
        'brac.tender.submission.criteria', string='Default submission Criteria'
    )
    brac_tender_submission_id = fields.One2many(
        comodel_name='rfq.additional.tender.submission.criteria',
        inverse_name='rfq_id', string="Quotation Submission Criteria", copy=True, auto_join=True
    )
    brac_tender_template_id = fields.Many2one(
        comodel_name='brac.tender.template', string="Tender Template", copy=True, ondelete='set null'
    )
    tender_type = fields.Selection([
        ('quotation_method', "QM"),
        ('ltm', "LTM"),
        ('dp-ss', "DP-SS"),
        ('direct_purchase', "DP"),
        ('framework_purchase', "FP"),
        ('otm', 'OTM'),
    ],
        string="Template Type"
    )
    tender_doc = fields.Html(string='Tender Template Docs', store=True)
    procurement_id = fields.Many2one(
        comodel_name='procurement.process', string='Procurement Process', ondelete='set null'
    )
    approval_config_id = fields.Many2one(
        'approval.config', string='Approval TOA',
        domain="[('approval_type', '=', 'rfq'), ('approval_subtype', '=', purchase_type), ('company_id', '=', company_id), ('approval_dept', '=', concern_dept)]",copy=False,
    )
    stage_id = fields.Many2one(
        "approval.line", "Approval Stage", copy=False, tracking=True,
        domain="[('config_id', '=', approval_config_id), ('config_id', '!=', False)]",
    )
    user_can_approve = fields.Boolean(
        "Can Approve", default=False, compute="_compute_user_requisition_can_approve",
    )
    is_user_approver = fields.Boolean(string='Is User Approver', compute='_compute_is_user_approver')
    tender_submission_date = fields.Date(
        string='Quotation Submission Deadline',
        tracking=True,
        default=lambda self: datetime.today() + timedelta(days=7)
    )
    tender_opening_date = fields.Date(string='Quotation Opening Date', tracking=True, default=lambda self: datetime.today() + timedelta(days=7))
    offer_validity_date = fields.Integer(string='Offer Validity Days', default=1)
    submission_place = fields.Char(
        string='Quotation Submission Place', compute='_compute_opening_place')
    opening_place = fields.Char(string='Quotation Opening Place', compute='_compute_opening_place')
    is_noal = fields.Boolean(string="Is NOAL", default=False)
    is_alternative_offer = fields.Boolean(string="Is Alternative Offer", default=False)
    terms_condition_id = fields.Many2one(
        string='Terms AND Condition', comodel_name='brac.terms.condition', readonly=False,
        store=True, domain="[('terms_type', '=', procurement_method)]"
    )
    description = fields.Html(string='Description')
    performance_template_id = fields.Many2one(
        string='Select Ps INFO Template', comodel_name='performance.security.template', readonly=False, store=True
    )
    security_description = fields.Html(string='Performance Security Template', store=True)
    recommender = fields.Many2one(string='Recommender', comodel_name='res.users', store=True)
    approver = fields.Many2one(string='Approver', comodel_name='res.users', store=True)
    default_evaluation_criteria_ids = fields.Many2many('brac.evaluation.criteria', string='Default Evaluation Criteria')
    period_type = fields.Selection(
        [
            ('days', "Days"),
            ('months', "Months"),
            ('years', "Years"),
        ], default='days', string="Period", tracking=True, required=False, readonly=False
    )
    tender_doc_fees_money = fields.Float(string="Quotation Document Fee", required=False)
    tender_security_amount = fields.Float(string="Quotation Security Money")
    advance_amount = fields.Float(string="Advance Amount", required=False)
    tender_see_amount = fields.Float(string="Quotation Security Amount")
    noal_template_id = fields.Many2one(
        string='Select NOAL Template', comodel_name='noal.template', readonly=False, store=True
    )
    noal_template = fields.Html(string='NOAL Template', store=True)
    copy_from_requisition = fields.Boolean(string="Delivery Schedule same as Requisition", default=False, tracking=True)
    subject = fields.Char(string="Report Subject")
    body = fields.Text(string='Report body')
    per_security = fields.Boolean(string='Performance Security', default=False)
    per_security_doc = fields.Html(
        string='Performance Security Doc', store=True,
        default="""
        <p>The successful bidder has to deposit 5% of the quoted price in the form of Pay Order/BG in favor of 
        'BRAC'. In case of failing to deliver of goods in time, performance security will be forfeited. 
        Security money will be returned AFTER COMPLETION OF WARRANTY PERIOD following an 
        application to the Head of Procurement.</p>
        """
    )
    is_review = fields.Boolean(string='Is Review', default=False)
    late_submission_count = fields.Integer(
        string='Late Submissions',
        compute='_compute_late_submission_count'
    )

    vendor_assignment_id = fields.Many2one(
        'res.partner', string="Selected Assigned Vendor",
        domain="[('id', 'in', assigned_vendor_ids), ('is_vendor', '=', True)]",
    )
    assigned_vendor_ids = fields.Many2many(
        'res.partner',
        string="Assigned Vendor IDs",
        compute='_compute_assigned_vendor_ids',
        store=True
    )
    total_amount = fields.Float(string="Total Amount", compute='_compute_total_amount', store=True)

    @api.onchange('tender_submission_date')
    def _onchange_tender_submission_date(self):
        for rec in self:
            if rec.tender_submission_date:
                rec.tender_opening_date = rec.tender_submission_date

    @api.depends('line_ids')
    def _compute_total_amount(self):
        for record in self:
            total = sum(line.subtotal for line in record.line_ids)
            record.total_amount = total
    @api.depends('initiator')
    def _comp_res_person(self):

        for record in self:
            if record.initiator:
                employee = self.env['hr.employee'].search([
                    ('user_id', '=', record.initiator.id)
                ], limit=1)
                record.res_person = employee.id
            else:
                record.res_person = False

    @api.depends(
        'company_id',
        'company_id.street',
        'company_id.city',
        'company_id.country_id'
    )
    def _compute_opening_place(self):
        for record in self:
            if record.company_id:
                parts = [
                    record.company_id.street or '',
                    record.company_id.city or '',
                    record.company_id.country_id.name if record.company_id.country_id else ''
                ]
                value = ', '.join([p for p in parts if p])
            else:
                value = ''

            # assign BOTH fields
            record.opening_place = value
            record.submission_place = value

    @api.depends('vendor_assignment_ids.vendor_id')
    def _compute_assigned_vendor_ids(self):
        for record in self:
            # Get all vendor IDs from the assignment table
            vendor_ids = record.vendor_assignment_ids.mapped('vendor_id').ids
            record.assigned_vendor_ids = [(6, 0, vendor_ids)]

    def _compute_late_submission_count(self):
        for record in self:
            record.late_submission_count = self.env['late.quotation.submission.log'].search_count([
                ('rfq_id', '=', record.id)
            ])

    @api.onchange('department_name')
    def _onchange_department_name(self):
        for record in self:
            if record.department_name and record.department_name.manager_id:
                record.technical_partner_id = record.department_name.manager_id.id
            else:
                record.technical_partner_id = False

    def action_view_late_submissions(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Late Submission Logs',
            'res_model': 'late.quotation.submission.log',
            'view_mode': 'list,form',
            'domain': [('rfq_id', '=', self.id)],
            'context': {'create': False}
        }

    def review_rfq(self):
        purchase_orders = self.env['purchase.order'].search([
            ('rfq_id','=', self.id),
            ('state','!=', 'cancel')
        ])
        if purchase_orders:
            po_names = ", ".join(purchase_orders.mapped('name'))
            raise UserError(_(
                "You cannot review this RFQ because the following Purchase Order(s) "
                "have already been created from it:\n%s\n\n"
                "Please cancel these Purchase Order(s) before reviewing."
            ) % po_names)
        return {
            'type': 'ir.actions.act_window',
            'name': _('RFQ Review'),
            'res_model': 'rfq.review.wizard',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'rfq_id': self.id,
            },
        }

    def get_record_url(self):
        """Prepare current item url."""
        # Retrieve the base URL
        base_url = request.httprequest.host_url

        # Define your parameters
        record_id = self.id
        model_name = self._name
        # Replace with the actual menu and action IDs for your case+
        menu_id = 322  # Example menu_id

        # Construct URL
        params = {
            'id': record_id,
            'model': model_name,
            'view_type': 'form',
            'menu_id': menu_id
        }
        query_string = parse.urlencode(params)
        record_url = f"{base_url}web?#" + query_string

        return record_url

    def unlink(self):
        for record in self:
            if record.state != 'draft':
                raise UserError(_("You cannot delete a record that is not in draft state."))

        # Adjusted field name
        self.mapped('rfq_approval_history_ids').unlink()

        return super(RequestForQuotation, self).unlink()

    def action_send_email(self, next_stage):
        """Send mail to Next approver with RFQ Item visit link"""
        self.ensure_one()
        template = self.env.ref('brac_procurement.rfq_send_mail_template')
        # prepare current website url
        current_url = self.get_record_url()
        if not template:
            raise UserError("Email template not found!")

        approval_config = self.approval_config_id
        if not approval_config:
            raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))

        approval_user_emails = [email_list.email for email_list in next_stage.user_ids]
        template.send_mail(
            self.id,
            email_values={
                'email_to': ','.join(approval_user_emails),
                'email_from': self.env.user.email if self.env.user.email else self.company_id.email,
                'subject': "Request for Quotation approval mail",
                'body_html': Markup(
                    f"""Dear Sir / Madam,  
                            <p>
                                A Requisition is waiting({next_stage.name}) for your approval</br> 
                                Please click on the link below to see the requisition. </br>
                                <a target="_blank" href='{current_url}'>RFQ Link</a>
                            </p>
                        """
                ),
            }, force_send=True
        )

    def action_send_rfq_email(self):
        self.ensure_one()
        context = self.env.context

        vendor_assignment = context.get('vendor_assignment_id')
        vendor_partner = self.env['res.partner'].browse(vendor_assignment) if vendor_assignment else False

        template = self.env.ref('brac_procurement.rfq_mail_template', raise_if_not_found=False)
        if not template:
            raise UserError(_("Email template not found!"))

        responsible_emails = []
        if self.res_person and self.res_person.work_email:
            responsible_emails.append(self.res_person.work_email)

        company_emails = []
        if self.company_id and self.company_id.email:
            company_emails.append(self.company_id.email)
        if self.company_id and self.company_id.child_ids:
            company_emails += [c.email for c in self.company_id.child_ids if c.email]

        vendor_emails_to_selected = []
        vendor_ids = []

        if vendor_partner and vendor_partner.email:
            vendor_emails_to_selected.append(vendor_partner.email)
            vendor_ids.append(vendor_partner.id)

        compose_ctx = {
            'default_model': 'request.for.quotation',
            'default_res_ids': self.ids,
            'default_use_template': bool(template),
            'default_template_id': template.id,
            'default_composition_mode': 'comment',
            'default_partner_ids': vendor_ids,
            'default_subject': self.subject,
            'default_email_to': ','.join(vendor_emails_to_selected),
            'default_email_cc': ','.join(responsible_emails + company_emails),
            # 'default_email_bcc': ','.join(vendor_emails_bcc),
            'mark_rfq_as_sent': True,
            'force_email': True,
            'default_rfq_id': self.id,
        }

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'mail.compose.message',
            'view_mode': 'form',
            'target': 'new',
            'context': compose_ctx,
        }

    @api.onchange('performance_template_id')
    def update_security_tem(self):
        for record in self:
            if record.performance_template_id:
                record.security_description = record.performance_template_id.performace_security_template or ""
            else:
                record.security_description = ""

    @api.depends('company_id')
    def _compute_terms_condition_id(self):
        for record in self:
            if record.company_id:
                # Find the terms and conditions record for the current company
                terms_condition = self.env['brac.terms.condition'].search(
                    [('company_id', '=', record.company_id.id),
                     ('terms_type', '=', record.procurement_method)], limit=1
                )
                # Set the terms_condition_id if a matching record is found
                record.terms_condition_id = terms_condition.id if terms_condition else False
                # record.description = terms_condition.description if terms_condition else False
            else:
                record.terms_condition_id = False

    @api.onchange('approval_config_id')
    def onchange_approval_config_id(self):
        for rec in self:
            if rec.approval_config_id:
                rec.stage_id = self.env["approval.line"].search([('config_id', '=', rec.approval_config_id.id)],
                                                                limit=1).id

    @api.onchange('purchase_type', 'concern_dept', 'company_id')
    def _onchange_approval_config_id(self):
        for rec in self:
            domain = [
                ('approval_type', '=', 'rfq'),
                ('company_id', '=', rec.company_id.id),
                ('approval_subtype', '=', rec.purchase_type),
                ('approval_dept', '=', rec.concern_dept.id),
            ]
            return {'domain': {'approval_config_id': domain}}

    @api.onchange('terms_condition_id')
    def update_description(self):
        for record in self:
            if record.terms_condition_id:
                # Update fields based on the related terms and conditions
                record.description = record.terms_condition_id.brac_terms_condition or ""
                record.subject = record.terms_condition_id.subject or ""
                record.body = record.terms_condition_id.body or ""
            else:
                # Reset fields if no terms_condition_id is set
                record.description = ""
                record.subject = ""
                record.body = ""

    @api.onchange('noal_template_id')
    def update_info(self):
        for record in self:
            if record.noal_template_id:
                # Directly access the related terms and conditions text
                record.noal_template = record.noal_template_id.noal_template or ""
            else:
                record.noal_template = ""

    def _compute_user_requisition_can_approve(self):
        for records in self:
            if records.sudo().stage_id.self_approval:
                if self.env.user in records.stage_id.initiator_id:
                    records.sudo().user_can_approve = True
                    return
            else:
                current_sequence = records.stage_id.sequence
                next_stage = self.env['approval.line'].sudo().search(
                    [
                        ("sequence", ">", current_sequence),
                        ("config_id.approval_type", "=", 'purchase_requisition')
                    ],
                    limit=1,
                )
                records.sudo().user_can_approve = (
                        self.env.user
                        in next_stage.approval_template_ids.mapped("user_ids")
                        + next_stage.approval_template_ids.mapped("group_ids.users")
                )

    @api.depends('stage_id.user_ids')
    def _compute_is_user_approver(self):
        for rec in self:
            is_erp_manager = False
            has_approval_access = self.env.user in rec.stage_id.user_ids

            # Check if the current user is in the 'erp_manager' group
            erp_manager_group = self.env.ref('base.group_erp_manager')
            if erp_manager_group and self.env.user in erp_manager_group.users:
                is_erp_manager = True

            rec.is_user_approver = has_approval_access or is_erp_manager

    @api.onchange('copy_from_requisition')
    def onchange_copy_from_requisition(self):
        for rec in self:
            if rec.copy_from_requisition:
                rec.action_copy_from_requisition()
            else:
                rec.delivery_schedule_ids = [[6, 0, []]]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                requested_date = datetime.today().date()
                company_id = vals.get('company_id') or self.env.company.id
                vals['name'] = self.env['ir.sequence'].with_company(company_id).next_by_code('request.for.quotation',
                                                                                             requested_date) or '/'

        # Call super() after processing vals_list
        return super(RequestForQuotation, self).create(vals_list)

    def add_product_line(self):
        self.line_ids.create({
            'rfq_id': self.ids,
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
            if records.state in ('done', 'cancel'):
                raise ValidationError(_("You cannot cancel Approval Data in Done or Draft stage"))
            records.state = 'cancel'
            for pp in records.procurement_id:
                pp.reset_lot()

    def confirm(self):
        for record in self:
            if not (record.vendor_assignment_ids and record.terms_condition_id):
                raise ValidationError(_("Need to add vendor and Terms & Condition"))
            record.sudo().write({"state": "approval_pending"})

    def send_back_note(self):
        """Open wizard to capture send-back note"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Send Back Note'),
            'res_model': 'send.back.wizard',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_note': '',
                'active_id': self.id,
                'active_model': self._name
            },
        }

    def approve_rfq(self):
        for record in self:
            if record.state != 'approval_pending':
                raise ValidationError(_(f"{record.name} you need to Select Approval Pending item."))

            if record.approval_config_id.id != self[0].approval_config_id.id:
                raise ValidationError(_(f"{record.name} you need to select same Approval TOA."))

            # Validation: Check if there are any product lines in the requisition
            if not record.line_ids:
                raise ValidationError(_("No products added to the requisition. Please add products to proceed."))

            # Validation: Check if the approval config exists
            # approval_config = self.env["approval.config"].search([("approval_type", "=", 'rfq')], limit=1)
            approval_config = record.approval_config_id
            if not approval_config:
                raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))

            current_stage_sequence = record.stage_id.sequence

            # Find the next stage based on the current stage's sequence
            next_stage = self.env['approval.line'].sudo().search(
                [
                    ('config_id', '=', approval_config.id),
                    ('sequence', '>', current_stage_sequence),
                ],
                order='sequence asc',  # Ensure it's ascending to get the immediate next stage
                limit=1
            )

            record._log_history(
                action_type='authorized',
                stage_id=self.stage_id.id,
                to_stage_id=next_stage.id if next_stage else False,
                note=_("Approved by %s") % self.env.user.name
            )

            if next_stage and self.env.user in record.stage_id.user_ids:
                # Check if the next stage is the final stage
                final_stage = approval_config.approval_line_ids.filtered(lambda line: line.is_final())

                # If the next stage is the final stage, mark the requisition as done
                record.write({'stage_id': next_stage.id, 'state': 'approval_pending'})
                record.line_ids.state = 'approval_pending'

                # send mail to next approver
                if next_stage.is_email_send:
                    self.action_send_email(next_stage)
            elif next_stage and self.env.user not in next_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")
            elif record.state == 'approval_pending':
                record.write({'state': 'done'})
                record.line_ids.state = 'done'
            else:
                # If no next stage, raise an error (this should technically not happen)
                raise ValidationError(_("No Approval Remaining"))

    def action_copy_from_requisition(self):
        """This method will copy delivery schedules from the associated Purchase Requisition(s)
        to the Request For Quotation's delivery schedule. And `sub&sum` remaining quantity to `RFQ_line` line.
        """

        if not self.req_ids:
            raise ValidationError(_('Please link at least one Purchase Requisition to this RFQ.'))

        # Clear existing delivery schedules if needed
        self.delivery_schedule_ids = [[6, 0, []]]

        for line in self.line_ids:
            requisition_schedules = line.requisition_line_id.deliver_schedule_ids
            line.deliver_schedule_ids = [[0, 0, {
                'rfq_id': self.id,
                'product_id': schedule.product_id.id,
                'assign_person': schedule.assign_person.id,
                'assigned_date': schedule.assigned_date,
                'accepted_date': schedule.accepted_date,
                'delivery_qty': schedule.delivery_qty,
                'receive_date': schedule.receive_date,
                'delivery_place': schedule.delivery_place.id,
                'uom_id': schedule.uom_id.id,
                'rfq_line_id': line.id
            }] for schedule in requisition_schedules]

        return True

    def time_extension_wizard(self):
        # update terms & condition
        # self.update_terms_and_condition_template()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Time Extension'),
            'res_model': 'rfq.time.extension.wizard',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_rfq_id': self.id,
                'default_submission_date': self.tender_submission_date,  # Adjust if needed tender_submission_date
                'default_opening_date': self.tender_opening_date,
                # 'default_delivery_qty':self.product_uom_qty,         # Adjust if needed
            },
        }

    """HTML template replace with dynamic value and make table"""

    @staticmethod
    def render_tender_criteria_table(record):
        """Generate the HTML table for (evaluation_criteria,tender_submission) in
        T&C Template based on all criteria.
        """
        table_header = """
                <table class="table border table-bordered text-center" border="1">
                    <thead>
                        <tr>
                            <th>SL</th>
                            <th>Particulars</th>
                            <th>Applicable/Not applicable</th>
                        </tr>
                    </thead>
                    <tbody>
                """

        # Consolidate all criteria lists for iteration
        criteria_lists = [
            # record.default_evaluation_criteria_ids,
            record.additional_evaluation_criteria_ids,
            # record.default_tender_criteria_ids,
            record.brac_tender_submission_id,
        ]
        table_rows = ""

        index_no = 1
        # Loop through each list in criteria_lists, generating rows for each line
        for criteria_list in criteria_lists:
            for line in criteria_list:
                row = f"""
                        <tr>
                            <td>{index_no}</td>
                            <td>{line.name}</td>
                            <td>Applicable</td>
                        </tr>
                    """
                table_rows += row
                index_no += 1

        table_footer = """
                        </tbody>
                    </table>
                    """
        return table_header + table_rows + table_footer

    @staticmethod
    def _render_delivery_date_and_location_table(record):
        """Generate the HTML table from the line_ids records."""
        table_header = """
                <table class="table border table-bordered text-center" border="1">
                    <thead>
                        <tr>
                            <th>Lot</th>
                            <th>Item</th>
                            <th>Quantity</th>
                            <th>Date</th>
                            <th>Location</th>
                        </tr>
                    </thead>
                    <tbody>
                """

        table_rows = ""
        for index, line in enumerate(record.delivery_schedule_ids, start=1):
            row = f"""
                    <tr>
                        <td>{line.rfq_line_id.lot_number}</td>
                        <td>{line.product_id.name}</td>
                        <td>{line.delivery_qty}</td>
                        <td>{(line.receive_date + timedelta(hours=6)).strftime('%d-%m-%Y %I:%M %p')}</td>
                        <td>
                        {line.delivery_place.company_id.name}, {line.delivery_place.partner_id.street}.
                        {line.assign_person.name}, Mobile No.: {line.assign_person.mobile_phone}
                        </td>
                    </tr>
                    """
            table_rows += row

        table_footer = """
                    </tbody>
                </table>
                """
        return table_header + table_rows + table_footer

    @api.onchange('brac_tender_template_id')
    def update_template(self):
        """Method to extract placeholders, find corresponding field values, and replace them."""
        for record in self:
            template_string = record.brac_tender_template_id.brac_template or ""

            # Find all placeholders of the form {{object.field_name}} in the template
            placeholders = re.findall(r'{{\s*object\.(.*?)\s*}}', template_string)

            # Iterate over placeholders and replace them with corresponding field values
            for placeholder in placeholders:
                field_value = utils.get_model_field_value(record, placeholder)

                # Replace the placeholder with the actual field value
                template_string = template_string.replace(
                    f'{{{{object.{placeholder}}}}}', str(field_value)
                )
            # Save the rendered template to the 'rendered_template' field
            record.tender_doc = template_string

    @api.onchange('terms_condition_id')
    def update_terms_and_condition_template(self):
        """Method to extract placeholders, find corresponding field values, and replace them."""
        for record in self:
            template_string = record.terms_condition_id.brac_terms_condition or ""

            # Find all placeholders of the form {{object.field_name}} in the template
            placeholders = re.findall(r'{{\s*object\.(.*?)\s*}}', template_string)

            # Find all table placeholders of the form {{table.line_field_name}} in the template
            table_placeholders = re.findall(r'{{\s*table\.(.*?)\s*}}', template_string)

            # Iterate over placeholders and replace them with corresponding field values
            for placeholder in placeholders:
                field_value = utils.get_model_field_value(record, placeholder)

                # Replace the placeholder with the actual field value
                template_string = template_string.replace(
                    f'{{{{object.{placeholder}}}}}', str(field_value)
                )
            # Iterate over table placeholders and replace them with corresponding table values
            if 'delivery_date_and_location' in table_placeholders:
                table_html = self._render_delivery_date_and_location_table(record)

                template_string = template_string.replace(
                    # here use Markup module to prevent html tag assci value
                    f'{{{{table.delivery_date_and_location}}}}', Markup(table_html)
                )

            if 'tender_criteria' in table_placeholders:
                table_html = self.render_tender_criteria_table(record)

                template_string = template_string.replace(
                    # here use Markup module to prevent html tag assci value
                    f'{{{{table.tender_criteria}}}}', Markup(table_html)
                )

            # Save the rendered template to the 'rendered_template' field
            record.description = template_string

    """HTML template replace with dynamic value"""


class TenderCommitteeFormation(models.Model):
    _name = 'tender.committee.formation'
    # _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Tender Committee Formation'

    rfq_id = fields.Many2one(
        comodel_name='request.for.quotation',
        string="RFQ Reference",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )
    member_type = fields.Selection([
        ('recommender', "Recommender"),
        ('approver', "Approver"),
    ], default='recommender', string="Member Type", required=False)

    request_type = fields.Selection([
        ('internal', "Internal"),
        ('external', "External"),
    ], default='internal', string=" Type", required=False)

    committee_type = fields.Selection([
        ('evaluation_committee', "Evaluation Committee"),
        ('opening_committee', "Opening Committee"),
    ], default='opening_committee', string="Committee Type", required=False)

    employee_id = fields.Many2one(string='Recommender/Approver', comodel_name='hr.employee', store=True)
    # approver = fields.Many2one(string='Approver', comodel_name='res.users', store=True)
    com_email = fields.Char(string='Email')
    com_contract = fields.Char(string='Phone')

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        if self.employee_id:
            self.com_email = self.employee_id.work_email  # Assuming the field in hr.employee is 'work_email'
            self.com_contract = self.employee_id.mobile_phone  # Assuming the field in hr.employee is 'mobile_phone'
        else:
            self.com_email = ''
            self.com_contract = ''


class RfqAdditionalEvaluationCriteria(models.Model):
    _name = 'rfq.additional.evaluation.criteria'
    _description = 'Additional Evaluation Criteria'

    name = fields.Char(string='Criteria name', required=True, copy=False)
    rfq_id = fields.Many2one('request.for.quotation', string='RFQ')
    evaluation_type = fields.Selection([
        ('financial', "Financial"),
        ('technical', "Technical"),
        ('legal', "Legal"),
    ], default='financial', string="Type", required=True)


class RfqAdditionalTenderSubmissionCriteria(models.Model):
    _name = 'rfq.additional.tender.submission.criteria'
    _description = 'Additional Tender Evaluation Criteria'

    name = fields.Char(string='Quotation Criteria', required=True, copy=False)
    tender_submission_type = fields.Selection(
        [
            ('both', "Both"),
            ('farm', "Farm"),
            ('individual', "Individual"),
        ],
        default='farm', string="Type", required=True
    )
    rfq_id = fields.Many2one(
        comodel_name='request.for.quotation',
        string="RFQ Reference",
        required=False,
        index=True,
        copy=False
    )


class RfqVendorAssignment(models.Model):
    _name = 'rfq.vendor.assignment'
    _description = 'RFQ Vendor Assignment'

    rfq_id = fields.Many2one(
        'request.for.quotation',
        string='RFQ Reference',
        required=True,
        ondelete='cascade'
    )
    vendor_id = fields.Many2one(
        'res.partner',
        string='Vendor',
        required=True,
        domain=[('is_vendor', '=', 1)]
    )
    contact_person = fields.Char(
        string='Contact Person',
        related='vendor_id.child_ids.name',
        readonly=False,
        store=True
    )
    email = fields.Char(
        string='Email',
        related='vendor_id.email',
        readonly=False,
        store=True
    )
    phone = fields.Char(
        string='Phone',
        related='vendor_id.mobile',
        readonly=False,
        store=True
    )
    invited = fields.Boolean(string='Invited', default=False)
    invited_date = fields.Datetime(string='Invited Date')
    responded = fields.Boolean(string='Responded', default=False)
    responded_date = fields.Datetime(string='Responded Date')
    notes = fields.Text(string='Notes')
    company_id = fields.Many2one('res.company', string='Company', related='rfq_id.company_id', store=True)

    # Add any other fields you might need

    _sql_constraints = [
        ('unique_vendor_per_rfq',
         'UNIQUE(rfq_id, vendor_id)',
         'Vendor already assigned to this RFQ!')
    ]

    def send_email(self):
        self.ensure_one()

        # Update the current vendor assignment record
        self.write({
            'invited': True,
            'invited_date': fields.Datetime.now()
        })
        self.rfq_id.write({
            'vendor_assignment_id': self.vendor_id.id,
        })

        rfq = self.rfq_id.sudo()
        if not rfq.exists():
            raise ValidationError(_("The related RFQ record no longer exists."))

        return rfq.with_context(vendor_assignment_id=self.vendor_id.id).action_send_rfq_email()

    def print_rfq(self):
        self.ensure_one()
        # Simply return the report action - no need to modify the rfq_id
        return self.env.ref('brac_procurement.action_report_request_for_quotation_vendor').report_action(self)


class MailTemplate(models.Model):
    _inherit = 'mail.template'

    email_bcc = fields.Char(
        string='Bcc',
        help='Blind carbon copy recipients (placeholders may be used here)'
    )


class MailComposeMessage(models.TransientModel):
    _inherit = 'mail.compose.message'

    # These fields already exist in the base model in Odoo 18, but if you need to customize them:
    email_cc = fields.Char(
        string='Cc',
        help='Carbon copy recipients',
        compute='_compute_email_cc',  # Optional: if you want computed values
        readonly=False,
        store=True
    )

    email_bcc = fields.Char(
        string='Bcc',
        help='Blind carbon copy recipients',
        compute='_compute_email_bcc',  # Optional: if you want computed values
        readonly=False,
        store=True
    )

    # Optional: Compute methods if you want dynamic values
    def _compute_email_cc(self):
        for record in self:
            # Add your custom logic here if needed
            record.email_cc = record.email_cc or ''

    def _compute_email_bcc(self):
        for record in self:
            # Add your custom logic here if needed
            record.email_bcc = record.email_bcc or ''

    # Your existing methods continue here...
    mass_mailing_id = fields.Many2one('mailing.mailing', string='Mass Mailing', ondelete='cascade')
    campaign_id = fields.Many2one('utm.campaign', string='Mass Mailing Campaign', ondelete='set null')
    mass_mailing_name = fields.Char(string='Mass Mailing Name',
                                    help='If set, a mass mailing will be created so that you can track its results in the Email Marketing app.')
    mailing_list_ids = fields.Many2many('mailing.list', string='Mailing List')
    rfq_id = fields.Many2one('request.for.quotation', string='Related RFQ')

    def action_send_mail(self):
        # Check if we have an RFQ associated with this wizard
        if self.rfq_id:
            # Get the selected partner IDs from the compose message
            selected_partner_ids = self.partner_ids.ids

            # Update only the vendor assignments that match selected partners
            if selected_partner_ids:
                vendor_assignments_to_update = self.rfq_id.vendor_assignment_ids.filtered(
                    lambda v: v.vendor_id.id in selected_partner_ids
                )

                vendor_assignments_to_update.write({
                    'invited': True,
                    'invited_date': fields.Datetime.now()
                })

        # Call the original method
        return super().action_send_mail()
