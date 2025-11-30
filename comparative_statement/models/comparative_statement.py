from urllib import parse
from markupsafe import Markup
from datetime import datetime
from num2words import num2words

from odoo.http import request
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError


class ComparativeStatement(models.Model):
    _name = 'comparative.statement'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'analytic.mixin', 'log.history.mixin']
    _description = 'Comparative Statement'
    _order = 'id desc'

    def _default_example_date(self):
        return self._context.get('date') or fields.Date.today()

    name = fields.Char(string='Comparative Statement ID', default=lambda self: _('New'), readonly=True)
    request_by_id = fields.Many2one('res.users', string="Request By", default=lambda self: self.env.user)
    date = fields.Date(string='Create Date', default=_default_example_date, store=True)
    quotation_ids = fields.One2many('cs.line', 'cs_id', string='Quotation Order', copy=False)
    lowest_price_ref = fields.Char(string='Lowest Price Ref')
    rfq_id = fields.Many2one('request.for.quotation', string='Request For Quotation')
    rfq_line_id = fields.Many2one('request.for.quotation.line', string='RFQ LOT')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, tracking=True)
    requisition_unit_price = fields.Float(string='Requisition Unit Price', compute='_compute_requisition_unit_price', store=True,)
    active = fields.Boolean(string='Active Record', tracking=True, default=True)

    archive_reason = fields.Char('Archive Reason', tracking=True)

    state = fields.Selection(
        [
            ('draft', "Draft"),
            ('approval_pending', "Approval Pending"),
            ('done', "Approved"),
            ('cancel', "Cancel"),
        ], default='draft', string="State", tracking=True, readonly=True
    )
    cs_approval_history_ids = fields.One2many(
        'approval.history', 'res_id', string="Approval History",
        domain=lambda self: [('res_model', '=', self._name), ('company_id', '=', self.company_id.id)],
    )
    approval_config_id = fields.Many2one(
        'approval.config', string='Approval TOA',
        domain="[('approval_type', '=', 'cs'), ('approval_subtype', '=', purchase_type), ('company_id', '=', company_id), ('approval_dept', '=', concern_dept)]"
    )
    stage_id = fields.Many2one(
        "approval.line", "Approval Stage", copy=False, tracking=True,
        domain="[('config_id', '=', approval_config_id), ('config_id', '!=', False)]",
    )
    user_can_approve = fields.Boolean("Can Approve", default=False, compute="_compute_user_requisition_can_approve")
    is_user_approver = fields.Boolean(string='Is User Approver', compute='_compute_is_user_approver')
    approver = fields.Many2one('res.users', string='Approver', store=True)
    is_pnt_show = fields.Boolean(string='PTN', default=False)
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
    awarded_history_ids = fields.One2many(
        'product.awarded.history', 'cs_id', string='Awarded History', domain="[('cs_id', '=', id)]"
    )
    recommendation_box = fields.Text(string='Recommendation Box')
    quotation_order_ids = fields.One2many(
        'quotation.order',
        'cs_id',
        string='Quotation Order IDs',
        domain=[('state', '=', 'done')],
        copy=True
    )

    def action_archive(self):
        """Open Archive Wizard to get reason"""
        return {
            'name': _('Archive Record'),
            'type': 'ir.actions.act_window',
            'res_model': 'cs.archive.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id},
        }

    def keep_review_history(self, from_stage, to_stage, note='Review'):
        self._log_history(
            action_type='review',
            stage_id=from_stage.id,
            to_stage_id=to_stage.id if to_stage else False,
            note=_("%s by %s") % (note, self.env.user.name)
        )

    @staticmethod
    def report_delivery_custom_date(date_time):
        """This method will return the delivery date of the record with + 6 hours from date_time value"""
        delivery_date = date_time + timedelta(hours=6)
        return delivery_date.strftime('%d-%m-%Y %I:%M %p')

    @api.onchange('purchase_type', 'concern_dept', 'company_id')
    def _onchange_approval_config_id(self):
        for rec in self:
            domain = [
                ('approval_type', '=', 'cs'),
                ('company_id', '=', rec.company_id.id),
                ('approval_subtype', '=', rec.purchase_type),
                ('approval_dept', '=', rec.concern_dept.id),
            ]
            return {'domain': {'approval_config_id': domain}}

    def copy(self, default=None):
        raise UserError(_('Duplicate Comparative Statement is not allowed'))

    def action_review_cs(self):
        """Open the Review Wizard for the CS."""
        self.ensure_one()

        return {
            'type': 'ir.actions.act_window',
            'name': _('Comparative Statement Review'),
            'res_model': 'cs.review.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'active_id': self.id,
                'active_model': 'comparative.statement',
            },
        }

    def action_compare_quotation_lines(self):
        self.ensure_one()
        qo_line_ids = []
        for quotation_order in self.quotation_order_ids:
            qo_line_ids.extend(quotation_order.qo_vender_ids.ids)  # use .ids
        if not qo_line_ids:
            raise UserError(_("No quotation orders are linked to this Comparative Statement."))

        ctx = dict(
            self.env.context,
            search_default_groupby_product=True,
            comparative_statement_id=self.id,
            cs_state=self.state,
        )
        view_id = self.env.ref("comparative_statement.quotation_order_line_list_view").id
        return {
            "name": _("Compare Quotation Lines"),
            "type": "ir.actions.act_window",
            "view_mode": "list",
            "res_model": "quotation.line",
            "views": [(view_id, "list")],
            "domain": [("id", "in", qo_line_ids), ("is_addition_cost", "=", False),('cs_quotation_order_ids.state','=','done')],
            "context": ctx,
        }


    def get_record_url(self):
        """Prepare current item url."""
        base_url = request.httprequest.host_url

        # Define your parameters
        record_id = self.id
        model_name = self._name
        menu_id = 322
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

    def action_send_email(self, next_stage):
        """Send mail to Next approver with CS Item visit link"""
        template = self.env.ref('comparative_statement.cs_send_mail_template')
        # prepare current website url
        current_url = self.get_record_url()
        approval_config = self.env["approval.config"].search([("approval_type", "=", 'cs')], limit=1)
        if not approval_config:
            raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))
        approval_user_emails = [email_list.email for email_list in next_stage.user_ids]
        template.send_mail(
            self.id,
            email_values={
                'email_to': ','.join(approval_user_emails),
                'email_from': self.env.user.email,
                'subject': "Comparative Statement approval mail",
                'body_html': Markup(
                    f"""Dear Sir / Madam,  
                        <p>
                            A Comparative Statement item waiting ({next_stage.name}) for your approval</br> 
                            Please click on the link below to see the requisition. </br>
                            <a class="btn btn-info" target="_blank" href='{current_url}'>CS Link</a>
                        </p>
                    """
                ),
            }, force_send=True
        )

    @api.onchange('approval_config_id')
    def onchange_approval_config_id(self):
        for rec in self:
            if rec.approval_config_id:
                rec.stage_id = self.env["approval.line"].search(
                    [('config_id', '=', rec.approval_config_id.id)], limit=1).id

    @api.depends('rfq_line_id.requisition_line_id.price_unit')
    def _compute_requisition_unit_price(self):
        for record in self:
            # Set the requisition unit price from the related `price_unit` if available
            record.requisition_unit_price = record.rfq_line_id.requisition_line_id.price_unit or 0.0

    def update_position(self):
        # Sort the quotation lines by subtotal in ascending order
        if quotation_lines := self.quotation_ids:
            quotation_lines.write({'position': 'Non Responsive'})

            # filtered_quotation_lines = quotation_lines.filtered(lambda line: line.vendor_status == 'responsive')
            # quotation_lines_sorted = sorted(filtered_quotation_lines, key=lambda line: line.price_subtotal)
            # for index, line in enumerate(quotation_lines_sorted):
            #     line.position = num2words(index + 1, to='ordinal_num')

            responsive_lines = quotation_lines.filtered(lambda line: line.vendor_status == 'responsive')
            lines_by_product = {}
            for line in responsive_lines:
                product_id = line.product_id.id
                if product_id not in lines_by_product:
                    lines_by_product[product_id] = []
                lines_by_product[product_id].append(line)

            for product_id, lines in lines_by_product.items():
                product_lines_sorted = sorted(lines, key=lambda line: line.price_subtotal)
                for index, line in enumerate(product_lines_sorted):
                    position_ordinal = num2words(index + 1, to='ordinal_num')
                    line.write({'position': position_ordinal})

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _("New")) == _("New"):
                requested_date = datetime.today().date()
                new_seq = self.env['ir.sequence'].next_by_code(self._name, requested_date) or '/'
                vals['name'] = new_seq
        return super(ComparativeStatement, self).create(vals_list)

    def write(self, vals):
        awarded_lines = [line for line in self.quotation_ids if line.award_status == 'is_awarded']
        if self.state == 'done' and awarded_lines is True:
            raise ValidationError("You can't delete Comparative Statement")
        return super(ComparativeStatement, self).write(vals)

    def confirm(self):
        for record in self:
            # Check if the record is in draft state
            if record.state == 'draft':
                # Validate if approval_config_id is set
                if record.approval_config_id:
                    # Proceed to change the state to 'approval_pending'
                    record.sudo().write({"state": "approval_pending"})
                else:
                    # Raise an error if approval_config_id is not set
                    raise ValidationError(
                        _("Invalid Fields: Approval Config ID is required to confirm your CS.")
                    )
            else:
                raise ValidationError(
                    _("Invalid State: Only records in draft state can be confirmed.")
                )
            next_stage = self.stage_id.get_next_stage(self.approval_config_id.id, self.stage_id.sequence, self.company_id.id)
            record._log_history(
                action_type='authorized',
                stage_id=record.stage_id.id,
                to_stage_id=next_stage.id if next_stage else False,
                note=_("Confirmed by %s") % self.env.user.name
            )

    @api.depends('quotation_ids.price_unit', 'quotation_ids.vendor_status')
    def _check_price_v_status(self):
        """
        This method checks if the price_unit of the quotation is greater than the price_unit of
        the requisition line. If it is greater, it automatically sets the vendor_status to 'non_responsive'.
        If someone tries to manually set it to 'responsive', it raises a ValidationError.
        """
        for rec in self:
            if not (rec.rfq_line_id and rec.quotation_ids):
                continue

            for quotation in rec.quotation_ids:
                vendor_name = quotation.vendor_id.display_name
                if (
                    (quotation.price_unit > rec.rfq_line_id.requisition_line_id.price_unit)
                        and quotation.vendor_status != 'non_responsive'
                ):
                    # if quotation.vendor_status != 'non_responsive':
                    raise ValidationError(
                        _(
                            "The product unit price for '%s' is greater than the requisition unit price. "
                            "Please manually set the vendor PTN or Review Requisition to proceed."
                          ) % vendor_name
                    )

                elif quotation.vendor_status == 'responsive' and (quotation.price_unit > rec.rfq_line_id.price_unit):
                    raise ValidationError(
                        _("The product unit price is greater than the requisition unit price. "
                          "Please make the vendor non-responsive to proceed.")
                    )

    def action_approval_cancel(self):
        for record in self:
            current_state = record.stage_id
            if record.state == 'done':
                raise ValidationError(
                    _("You cannot cancel Approval Data in 'Done' stage")
                )

            # Perform the cancellation logic
            record.state = 'cancel'
            record._log_history(
                action_type='cancel',
                stage_id=current_state.id,
                note=_("Cancel by %s") % self.env.user.name
            )

        # Call action_archive once and return its result
        return self.action_archive()

    def approve_cs(self):
        for record in self:
            if record.state != 'approval_pending':
                raise ValidationError(_(f"{record.name} you need to Select Approval Pending item."))

            if record.approval_config_id.id != self[0].approval_config_id.id:
                raise ValidationError(_(f"{record.name} you need to select same Approval TOA."))

            # Validation: Check if the approval config exists
            approval_config = record.approval_config_id
            if not approval_config:
                raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))
            current_stage_sequence = record.stage_id.sequence
            # Find the next stage based on the current stage's sequence
            next_stages = self.env['approval.line'].sudo().search(
                [
                    ('config_id', '=', approval_config.id),
                    ('sequence', '>', current_stage_sequence),
                ],
                order='sequence asc',
            )
            next_stage = self.stage_id.get_next_stage(self.approval_config_id.id, current_stage_sequence, self.company_id.id)
            has_next_stage = True if len(next_stages) == 1 else False

            record._log_history(
                action_type='authorized',
                stage_id=self.stage_id.id,
                to_stage_id=next_stage.id if next_stage else False,
                note=_("Approved by %s") % self.env.user.name
            )

            if has_next_stage and self.env.user in record.stage_id.user_ids:
                record.is_pnt_show = True  # Show PTN button if applicable

            if next_stage and self.env.user in record.stage_id.user_ids:
                # Move to the next stage and mark state as approval_pending
                record.write({'stage_id': next_stage.id, 'state': 'approval_pending'})
                # Send email if configured to do so
                if next_stage.is_email_send:
                    self.action_send_email(next_stage)

            elif next_stage and self.env.user not in next_stage.user_ids:
                raise UserError(_("You are not allowed to approve this stage."))
            elif record.state == 'approval_pending':
                if record.awarded_history_ids:
                    record.write({'state': 'done'})
                else:
                    raise ValidationError(_("No Awarded Data Found"))
            else:
                raise ValidationError(_("No Approval Remaining"))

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

    def final_approved(self):
        for rec in self:
            ApprovalHistory = self.cs_approval_history_ids.sudo()

            # Get the latest authorized record
            final_approved = ApprovalHistory.search([
                ("action_type", "=", "authorized"),
                ('res_model', '=', rec._name),
                ('company_id', '=', rec.company_id.id)
            ], order="id desc", limit=1)

            if final_approved:
                # Get the previous record before final authorized
                previous_stage = ApprovalHistory.search([
                    ('res_model', '=', rec._name),
                    ('company_id', '=', rec.company_id.id),
                    ('id', '<', final_approved.id)
                ], order="id desc", limit=1)

                return {
                    'final_approved_user': final_approved.user_id.name,
                    'previous_stage_user': previous_stage.user_id.name,
                }

    def additional_product_report_data(
            self, qo_line, product_name, vendor_name, vendor_totals, price_subtotal, addition_cost, last_price_unit
    ):
        """Handle additional cost lines."""
        self.ensure_one()

        product_info = addition_cost.setdefault(product_name, {
            "product": product_name,
            "product_qty": qo_line.product_qty,
            "vendors": [],
            "remarks": qo_line.remark,
            "recomment_vendors": [],
        })

        # add vendor info
        product_info["vendors"].append({
            "vendor": vendor_name,
            "quoted_price": "-",  # always dash for additional cost
            "last_po_price": last_price_unit,  # Add last PO price
            "negotiated_price": qo_line.price_unit,
            "price_subtotal": price_subtotal,
        })

        if vendor_name not in product_info["recomment_vendors"]:
            product_info["recomment_vendors"].append(vendor_name)
        vendor_totals[vendor_name] = vendor_totals.get(vendor_name, 0) + price_subtotal

    def action_prepare_comparative_report_data(self):
        self.ensure_one()
        product_wise_data = {}
        vendor_totals = {}
        addition_cost = {}
        vendor_position = []

        for qo_id in self.quotation_order_ids.sorted(key=lambda q: q.price_total):  # qo order ids
            vendor_name = qo_id.vendor_id.name
            cs_position = qo_id.cs_position
            vendor_position.append(cs_position)

            for qo_line in qo_id.qo_vender_ids:  # quotation line
                product_name = qo_line.product_id.name
                cs_line = self.quotation_ids.filtered(lambda l: l.qo_line.id == qo_line.id)
                last_price_unit = cs_line.last_po_line_id.price_unit if cs_line and cs_line.last_po_line_id else 0

                # append vendor line
                price_subtotal = (
                    qo_line.approve_qty * qo_line.price_unit
                    if qo_line.approve_qty
                    else qo_line.product_qty * qo_line.price_unit
                )
                quoted_product_price = self.env['price.history'].search([
                    ('qo_id', '=', qo_id.id),
                    ('qo_line_id', '=', qo_line.id)
                ], order='id asc', limit=1)
                quoted_price = qo_line.lot_id.price_unit if qo_line.lot_id else 0

                if qo_line.is_addition_cost:
                    self.additional_product_report_data(
                        qo_line, product_name, vendor_name, vendor_totals,
                        price_subtotal, addition_cost, last_price_unit  # Pass last_price_unit
                    )
                    continue

                product_info = product_wise_data.setdefault(product_name, {
                    "product": product_name,
                    "product_qty": qo_line.product_qty,
                    "vendors": [],
                    "remarks": qo_line.remark,
                    "recomment_vendors": [],
                })

                product_info["vendors"].append({
                    "vendor": vendor_name,
                    "quoted_price": quoted_product_price.old_price if quoted_product_price else quoted_price,
                    "last_po_price": last_price_unit,  # Add last PO price here
                    "negotiated_price": qo_line.price_unit,
                    "price_subtotal": price_subtotal
                })

                if qo_line.is_award and vendor_name not in product_info["recomment_vendors"]:
                    product_info["recomment_vendors"].append(vendor_name)

                vendor_totals[vendor_name] = vendor_totals.get(vendor_name, 0) + price_subtotal

        for cs_product in self.awarded_history_ids:
            product_wise_data[cs_product.product_id.name]["approve"] = cs_product.product_id.name

        # now compute and add lowest_quotated_supplier for each product
        for product_name, pdata in product_wise_data.items():
            vendors = pdata["vendors"]
            lowest_vendor = min(
                vendors,
                key=lambda v: v["negotiated_price"]  # or v["price_subtotal"]
            )
            pdata["lowest_quotated_supplier"] = {
                "vendor": lowest_vendor["vendor"],
                "quoted_price": lowest_vendor["quoted_price"],
                "last_po_price": lowest_vendor["last_po_price"],  # Include last PO price in lowest vendor
                "negotiated_price": lowest_vendor["negotiated_price"],
                "price_subtotal": lowest_vendor["price_subtotal"],
            }
        return {
            "report_data": list(product_wise_data.values()),
            "vendor_totals": vendor_totals,
            "addition_cost": list(addition_cost.values()),
            "recommendation_box": self.recommendation_box,
            "vendor_position": vendor_position
        }


class CSQuotationLine(models.Model):
    _name = 'cs.line'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'CS Quotation Line'

    name = fields.Char(string='Quotation ID', default=lambda self: _('New'), copy=False, readonly=True, tracking=True)
    vendor_id = fields.Many2one('res.partner', string='Vendor', tracking=True)
    partner_ref = fields.Char(string='Vendor Reference')
    expected_delivery_days = fields.Integer(string='Expected Delivery Days', tracking=True)
    payment_terms = fields.Char(string='Payment Terms')
    vat_and_ait = fields.Selection(
        [('including_vat_tax', 'Including VAT and Tax'),
         ('excluding_vat_tax', 'Excluding VAT and Tax'),
         ('vat_exclude_tax_include', 'VAT Exclude Tax Included'),
         ('vat_exempted_tax_include', 'VAT Exempted Tax Included'),
         ('vat_include_tax_exempted', 'VAT Included Tax Exempted')], default='including_vat_tax', string='VAT & AIT'
    )
    position = fields.Char(string='Position', tracking=True, compute='update_positions', store=True)
    vendor_specification = fields.Text(string='Vendor Specification')
    price_unit = fields.Float(string='Unit Price')

    local_price_unit_currency_id = fields.Many2one('res.currency', string='Local Currency', tracking=True)
    foreign_price_unit = fields.Float(string='Unit Price(Foreign)', tracking=True)
    foreign_price_unit_currency_id = fields.Many2one('res.currency', string='Foreign Currency', tracking=True)

    price_subtotal = fields.Float(string='Subtotal')
    foreign_price_subtotal = fields.Float(string='Subtotal(Foreign)')
    rfq_id = fields.Many2one('request.for.quotation', string='RFQ')
    rfq_line_id = fields.Many2one('request.for.quotation.line', string='RFQ Line')
    cs_id = fields.Many2one('comparative.statement', string='CS')
    product_qty = fields.Float(string='Qty.')
    approve_qty = fields.Float(related='qo_line.approve_qty', string='Approved quantity', store=False)
    qo_line = fields.Many2one(comodel_name='quotation.line', string="QO Line", copy=True)
    qo_id = fields.Many2one(related='qo_line.cs_quotation_order_ids', string="Quotation Order", copy=True, store=True)
    product_id = fields.Many2one(related='qo_line.product_id', string='Product', store=True)
    vendor_status = fields.Selection(
        selection=[('responsive', 'Responsive'), ('non_responsive', "Non-Responsive")],
        default='responsive', string='Vendor Status'
    )
    award_status = fields.Selection(related='qo_line.cs_status', string='Award Status', store=False)
    line_state = fields.Selection(
        selection=[('in_ptn', 'PTN'), ('not_ptn', "Not In PTN")], default='not_ptn', string='PTN Status'
    )
    remark = fields.Text(related='qo_line.remark', string="Remark", store=True)
    last_po_line_id = fields.Many2one(
        'purchase.order.line',
        string="Last Purchase Order Line",
        compute="_compute_last_po_data",
        store=True,
        readonly=False
    )
    last_price_unit = fields.Float(
        string="Last PO Price",
        related="last_po_line_id.price_unit",
        store=True,
        readonly=False
    )

    @api.depends('product_id')
    def _compute_last_po_data(self):
        """
        Get the last approved PO line for the product
        based on purchase.order.date_approve.
        """
        for rec in self:
            if not rec.product_id:
                rec.last_po_line_id = False
                rec.last_price_unit = 0.0
                continue

            # Search PO lines by product
            po_lines = self.env['purchase.order.line'].search(
                [
                    ('product_id', '=', rec.product_id.id),
                    ('order_id.partner_id', '=', rec.vendor_id.id),
                    ('order_id.state', 'in', ['purchase', 'done']),
                    ('order_id.date_approve', '!=', False),
                ],
                limit=1,
                order='id desc'  # fallback ordering
            )

            # Sort them in Python by order_id.date_approve
            last_po_line = sorted(
                po_lines,
                key=lambda l: l.order_id.date_approve or fields.Datetime.from_string("1970-01-01"),
                reverse=True
            )[:1]

            last_po_line = last_po_line[0] if last_po_line else False

            if last_po_line:
                rec.last_po_line_id = last_po_line.id
                rec.last_price_unit = last_po_line.price_unit
            else:
                rec.last_po_line_id = False
                rec.last_price_unit = 0.0

    @api.depends('vendor_status')
    def update_positions(self):
        # cs_line_ids = rec.cs_id.update_position()
        cs_line_ids = self.cs_id.quotation_ids
        cs_line_ids.write({'position': 'Non Responsive'})

        # filtered_quotation_lines = cs_line_ids.filtered(lambda line: line.vendor_status == 'responsive')
        # # Sort the filtered lines by price_subtotal
        # quotation_lines_sorted = sorted(filtered_quotation_lines, key=lambda line: line.price_subtotal)
        # # Assign position based on sorted order
        # for index, line in enumerate(quotation_lines_sorted):
        #     line.write({'position': num2words(index + 1, to='ordinal_num')})

        responsive_lines = cs_line_ids.filtered(lambda line: line.vendor_status == 'responsive')
        lines_by_product = {}
        for line in responsive_lines:
            product_id = line.product_id.id
            if product_id not in lines_by_product:
                lines_by_product[product_id] = []
            lines_by_product[product_id].append(line)

        for product_id, lines in lines_by_product.items():
            product_lines_sorted = sorted(lines, key=lambda line: line.price_subtotal)
            for index, line in enumerate(product_lines_sorted):
                position_ordinal = num2words(index + 1, to='ordinal_num')
                line.write({'position': position_ordinal})


    def view_quotation(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Quotation Order',
            'view_mode': 'form',
            'res_model': 'quotation.order',
            'res_id': self.qo_line.cs_quotation_order_ids.id,
            'context': "{'create': False}"
        }

    def check_price_v_status(self):
        vendor_name = self.vendor_id.display_name
        if self.price_unit > self.cs_id.rfq_line_id.requisition_line_id.price_unit:
            raise ValidationError(
                _("The product unit price for '%s' is greater than the requisition unit price. "
                  "Please manually set the vendor PTN or Review Requisition to proceed.") % vendor_name
            )

        elif self.vendor_status == 'responsive' and self.price_unit > self.cs_id.rfq_line_id.requisition_line_id.price_unit:
            raise ValidationError(
                _("The product unit price is greater than the requisition unit price. "
                  "Please make the vendor non-responsive to proceed.")
            )

    def is_awarded(self):
        # Check if the vendor's status is 'non_responsive'
        self.check_price_v_status()
        if self.vendor_status == 'non_responsive':
            raise ValidationError(
                _("The vendor cannot be awarded because their status is 'non_responsive'.")
            )

        # Proceed with awarding the vendor if they are responsive
        self.write({'award_status': 'is_awarded'})
        self.qo_line.is_award = True

        if self.cs_id and self.vendor_id:
            # Assuming 'awarded_partner_ids' is a Many2many field, add the vendor to the awarded list
            self.cs_id.write({
                'awarded_partner_ids': [(4, self.vendor_id.id)]  # Add vendor to awarded list
            })


class AwardedProductHistory(models.Model):
    _name = 'product.awarded.history'
    _description = 'Product Awarded History'
    _order = 'id desc'

    qo_id = fields.Many2one('quotation.order', string='Quotation Order')
    qo_line_id = fields.Many2one('quotation.line', string='Quotation Line')
    cs_id = fields.Many2one('comparative.statement', string='Comparative Statement')
    product_id = fields.Many2one('product.product', string='Product')
    qty = fields.Float(string='Quantity')
    unit_price = fields.Float(string='Unit Price')
    selected_vendor_id = fields.Many2one('res.partner', string='Selected Vendor')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    approve_note = fields.Text(string='Approve Note')
