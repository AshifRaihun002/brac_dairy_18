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
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    quotation_ids = fields.One2many('cs.quotation.line', 'cs_id', string='Quotation Order')
    lowest_price_ref = fields.Char(string='Lowest Price Ref')
    rfq_id = fields.Many2one('request.for.quotation', string='Request For Quotation')
    rfq_line_id = fields.Many2one('request.for.quotation.line', string='RFQ LOT')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, tracking=True)
    requisition_unit_price = fields.Float(
        string='Requisition Unit Price',
        compute='_compute_requisition_unit_price', store=True,
    )

    state = fields.Selection([
        ('draft', "Draft"),
        ('approval_pending', "Approval Pending"),
        ('done', "Approved"),
        ('cancel', "Cancel"),
    ],
        default='draft', string="State", tracking=True, required=True, readonly=True
    )
    cs_approval_history_ids = fields.One2many(
        'approval.history', 'res_id', string="Approval History",
        domain=lambda self: [('res_model', '=', self._name), ('company_id', '=', self.company_id.id)],
    )
    approval_config_id = fields.Many2one('approval.config', string='Approval TOA', domain="[('approval_type', '=', 'cs')]")

    stage_id = fields.Many2one(
        "approval.line", "Approval Stage",
        domain="[('config_id', '=', approval_config_id), ('config_id', '!=', False)]", copy=False, tracking=True,
    )
    user_can_approve = fields.Boolean("Can Approve", default=False, compute="_compute_user_requisition_can_approve")
    is_user_approver = fields.Boolean(string='Is User Approver', compute='_compute_is_user_approver')
    approver = fields.Many2one('res.users', string='Approver', store=True)
    is_pnt_show = fields.Boolean(string='PTN', default=False)
    # ptn_ids = fields.One2many(
    #     comodel_name='post.tender.negotiation', inverse_name='cs_id', string='Post Tender Negotiations', tracking=True
    # )

    def action_compare_quotation_lines(self):
        quotation_orders = self.mapped("quotation_ids.qo_line")
        if not quotation_orders:
            raise UserError(
                _("No quotation orders are linked to this Comparative Statement.")
            )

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
            "res_model": "cs.quotation.order.vendor",
            "views": [(view_id, "list")],
            "domain": [("cs_quotation_order_ids", "in", quotation_orders.ids)],
            "context": ctx,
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

    def action_send_email(self, next_stage):
        """Send mail to Next approver with CS Item visit link"""
        template = self.env.ref('comparative_statement.cs_send_mail_template')
        # prepare current website url
        current_url = self.get_record_url()
        approval_config = self.env["approval.config"].search([("approval_type", "=", 'cs')], limit=1)
        if not approval_config:
            raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))
        # current_stage_sequence = self.stage_id.sequence
        #
        # # Find the next stage based on the current stage's sequence
        # next_stage = self.env['approval.line'].sudo().search(
        #     [
        #         ('config_id', '=', approval_config.id),
        #         ('sequence', '>', current_stage_sequence),
        #     ],
        #     order='sequence asc',  # Ensure it's ascending to get the immediate next stage
        #     limit=1
        # )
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
                rec.stage_id = self.env["approval.line"].search([('config_id', '=', rec.approval_config_id.id)], limit=1).id

    # def add_ptn(self):
    #     for rec in self:
    #         existing_vendor_ids = rec.ptn_ids.mapped('vendor_id.id')
    #         selected_lines = rec.quotation_ids.filtered(
    #             lambda line: line.select and line.vendor_id.id not in existing_vendor_ids
    #         )
    #         if not selected_lines:
    #             raise ValidationError("You have to select at least one line to proceed or PTN already exist!!")
    #
    #         rec.ptn_ids = [
    #             (0, 0, {
    #                 'vendor_id': line.vendor_id.id,
    #                 'product_id': rec.product_id.id,  #
    #                 'cs_id': rec.id,
    #                 'cs_line_id': line.id
    #             })
    #             for line in selected_lines
    #         ]
    #         selected_lines.write({'line_state': 'in_ptn'})

    @api.depends('rfq_line_id.requisition_line_id.price_unit')
    def _compute_requisition_unit_price(self):
        for record in self:
            # Set the requisition unit price from the related `price_unit` if available
            record.requisition_unit_price = record.rfq_line_id.requisition_line_id.price_unit or 0.0

    def update_position(self):
        # Sort the quotation lines by subtotal in ascending order
        if quotation_lines := self.quotation_ids:

            # first set position None to regenerate position
            quotation_lines.write({'position': 'Non Responsive'})
            # Filter out lines where vendor_status is 'non_responsive'
            filtered_quotation_lines = quotation_lines.filtered(lambda line: line.vendor_status == 'responsive')

            # Sort the filtered lines by price_subtotal
            quotation_lines_sorted = sorted(filtered_quotation_lines, key=lambda line: line.price_subtotal)

            # Assign position based on sorted order
            for index, line in enumerate(quotation_lines_sorted):
                line.position = num2words(index + 1, to='ordinal_num')

            # Set the lowest price and bidder from the first line
            lowest_line = quotation_lines_sorted[0] if quotation_lines_sorted else None  # First line after sorting
            self.lowest_price = lowest_line.price_subtotal if lowest_line else 0.0
            self.lowest_bidder = lowest_line.vendor_id if lowest_line else None  # Assuming vendor_id is used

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
        for records in self:
            current_state = records.stage_id
            if records.state == 'done':
                raise ValidationError(
                    _("You cannot cancel Approval Data in 'Done' stage")
                )
            records.state = 'cancel'
            records._log_history(
                action_type='cancel',
                stage_id=current_state.id,
                note=_("Cancel by %s") % self.env.user.name
            )

    def approve_cs(self):
        for record in self:
            # Validation: Check if the approval config exists
            approval_config = record.approval_config_id
            if not approval_config:
                raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))

            current_stage_sequence = record.stage_id.sequence

            # # Get only selected quotation lines for approval
            selected_lines = record.quotation_ids.filtered(lambda line: line.select)

            # # Process the selected line
            if selected_lines:
                # Example: Process all selected lines
                for line in selected_lines:
                    line.select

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

                # Add validation when PTN button is shown

            if next_stage and self.env.user in record.stage_id.user_ids:
                # Move to the next stage and mark state as approval_pending
                record.write({'stage_id': next_stage.id, 'state': 'approval_pending'})
                # Send email if configured to do so
                if next_stage.is_email_send:
                    self.action_send_email(next_stage)

            elif next_stage and self.env.user not in next_stage.user_ids:
                raise UserError(_("You are not allowed to approve this stage."))
            elif record.state == 'approval_pending':
                record.write({'state': 'done'})
                if record.is_pnt_show:
                    if not selected_lines:
                        raise ValidationError(_("You must select at least one line to proceed to the next stage."))
                    if len(selected_lines) > 1:
                        raise ValidationError(_("Only one line can be selected for PTN. Please deselect other lines."))

                # if next_stage.is_email_send:
                #     self.action_send_email(next_stage)

                # Check if the vendor's status allows it to be awarded
                if selected_lines:
                    for line in selected_lines:
                        line.is_awarded()  # This will call `check_price_v_status` and ensure vendor is 'responsive'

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


class CSQuotationLine(models.Model):
    _name = 'cs.quotation.line'
    _description = 'CS Quotation Line'

    name = fields.Char(string='Quotation ID', default=lambda self: _('New'), copy=False, readonly=True, tracking=True)
    vendor_id = fields.Many2one('res.partner', string='Vendor', tracking=True)
    partner_ref = fields.Char(string='Vendor Reference')
    expected_delivery_date = fields.Date(string='Expected Delivery Date', tracking=True)
    payment_terms = fields.Char(string='Payment Terms')
    vat_and_ait = fields.Selection(
        [('included', 'Included'), ('excluded', 'Excluded')], default='excluded', string='VAT & AIT'
    )
    position = fields.Char(string='Position', tracking=True, compute='update_positions', store=True)
    vendor_specification = fields.Text(string='Vendor Specification')
    price_unit = fields.Float(string='Unit Price', required=True)

    local_price_unit_currency_id = fields.Many2one('res.currency', string='Local Currency', tracking=True)
    foreign_price_unit = fields.Float(string='Unit Price(Foreign)', required=True, tracking=True)
    foreign_price_unit_currency_id = fields.Many2one('res.currency', string='Foreign Currency', tracking=True)

    price_subtotal = fields.Float(string='Subtotal')
    foreign_price_subtotal = fields.Float(string='Subtotal(Foreign)')
    rfq_id = fields.Many2one('request.for.quotation', string='Request For Quotation')
    rfq_line_id = fields.Many2one('request.for.quotation.line', string='RFQ LOT')
    cs_id = fields.Many2one('comparative.statement', string='CS')
    product_qty = fields.Float(string='quantity')
    qo_line = fields.Many2one(
        comodel_name='cs.quotation.order.vendor', string="RFQ Line", copy=True, auto_join=True
    )
    vendor_status = fields.Selection(
        selection=[('responsive', 'Responsive'), ('non_responsive', "Non-Responsive")],
        default='responsive', string='Vendor Status'
    )
    award_status = fields.Selection(
        selection=[('is_awarded', 'Awarded'), ('not_awarded', "Nullified")], default='not_awarded', string='Award Status'
    )
    line_state = fields.Selection(
        selection=[('in_ptn', 'PTN'), ('not_ptn', "Not In PTN")], default='not_ptn', string='PTN Status'
    )
    select = fields.Boolean(string='Select', default=False)

    @api.depends('vendor_status')
    def update_positions(self):
        # cs_line_ids = rec.cs_id.update_position()
        cs_line_ids = self.cs_id.quotation_ids
        cs_line_ids.write({'position': 'Non Responsive'})

        filtered_quotation_lines = cs_line_ids.filtered(lambda line: line.vendor_status == 'responsive')

        # Sort the filtered lines by price_subtotal
        quotation_lines_sorted = sorted(filtered_quotation_lines, key=lambda line: line.price_subtotal)

        # Assign position based on sorted order
        for index, line in enumerate(quotation_lines_sorted):
            line.write({'position': num2words(index + 1, to='ordinal_num')})

        # Set the lowest price and bidder from the first line
        lowest_line = quotation_lines_sorted[0] if quotation_lines_sorted else None  # First line after sorting
        self.cs_id.lowest_price = lowest_line.price_subtotal if lowest_line else 0.0
        self.cs_id.lowest_bidder = lowest_line.vendor_id if lowest_line else None  # Assuming vendor_id is used

    def view_quotation(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Quotation Order',
            'view_mode': 'form',
            'res_model': 'cs.quotation.order',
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


# class PostTenderNegotiation(models.Model):
#     _name = 'post.tender.negotiation'
#     _description = 'Post Tender Negotiation'
#     user_id = fields.Many2one('res.users', string='Create By', default=lambda self: self.env.user)
#     vendor_id = fields.Many2one('res.partner', string='Vendor')
#     product_id = fields.Many2one('product.product', string='Product')
#     cs_id = fields.Many2one('comparative.statement', string='Comparative Statement')
#     cs_line_id = fields.Many2one('cs.quotation.line', string='CS Line')
#

