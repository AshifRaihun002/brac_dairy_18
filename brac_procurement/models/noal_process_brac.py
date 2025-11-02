import re
import base64
from base64 import b85decode
from datetime import datetime

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
from ..utils import utils


class NoalTemplate(models.Model):
    _name = 'noal.template'
    _inherit = ['mail.thread']
    _description = 'NOAL Template'

    name = fields.Char(string='Reference', required=True, copy=False, tracking=True, default='/')
    company_id = fields.Many2one('res.company', string='Select Company')
    noal_template = fields.Html('NOAL Template', help="This field is used to set NOAL Template", store=True)


class NotificationAwardLetter(models.Model):
    _name = 'notification.award.letter'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'analytic.mixin']
    _description = 'Award Notification Letter'
    _order = 'id desc'

    name = fields.Char(string='Reference', required=True, copy=False, tracking=True, readonly=True, default='/')
    initiator = fields.Many2one('res.users', string='Initiator', default=lambda self: self.env.user, auto_join=True,
                                readonly=True)
    rfq_id = fields.Many2one(
        comodel_name='request.for.quotation',
        string="RFQ Reference",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )
    company_id = fields.Many2one(comodel_name='res.company', readonly=True,
                                 default=lambda self: self.env.user.company_id)
    date = fields.Date(string='Date:', required=True, default=datetime.today(), )
    to = fields.Char(string='Mail TO')

    line_ids = fields.One2many(
        comodel_name='notification.award.letter.line',
        inverse_name='notification_aw_id',
        string="NOAL ID",
        copy=True, auto_join=True, tracking=True)

    ps_number = fields.Char(string='Performance Security No')
    ps_date = fields.Datetime(string='Performance Security Date')
    ps_amount = fields.Float(string='Performance Security Amount')

    state = fields.Selection([
        ('draft', "Draft"),
        ('accept', "Accept"),
        ('reject', "Rejected"),
    ], default='draft', string="State", tracking=True, required=True, readonly=True)
    vendor_id = fields.Many2one('res.partner', string='Vendor', required=True, tracking=True)
    noal_template_id = fields.Many2one('noal.template', string="NOAL Template")
    template_doc = fields.Html('NOAL Dcoument', help="This field is used to set NOAL Template", store=True)
    default_percentage = fields.Boolean(string='Default Percentage', default=False)
    percentage = fields.Float(string="Percentage", default=5.00)
    grand_total = fields.Float(string="Grand Total", compute="_get_grand_tatal_amount")
    grand_total_percentage = fields.Float(string="Grand Total Percentage", compute='_get_grand_tatal_amount')
    assign_employee_id = fields.Many2one('hr.employee', string="Assign Person")

    # @api.onchange('vendor_id')
    # def onchage_email_to(self):
    #     for rec in self:
    #         if rec.vendor_id:
    #             rec.to = rec.vendor_id.email or ''
    #         else:
    #             rec.to = ''

    @api.onchange('vendor_id')
    def _onchange_vendor_id(self):
        """Auto-fill the 'Mail To' field when vendor changes."""
        for rec in self:
            if rec.vendor_id:
                rec.to = rec.vendor_id.email or ''
            else:
                rec.to = ''
    @api.onchange('default_percentage')
    def onchange_default_percentage(self):
        self.ensure_one()
        if not self.default_percentage:
            self.percentage = 0.0
            self.grand_total_percentage = 0.0
        else:
            self.percentage = 5.0
        # update noal template
        self.render_template()

    @api.depends('percentage', 'line_ids.grand_total')
    def _get_grand_tatal_amount(self):
        for rec in self:
            rec.grand_total = sum(line.grand_total for line in rec.line_ids)
            rec.grand_total_percentage = rec.grand_total*(rec.percentage/100) if rec.percentage else 0.0
            # update noal template
            rec.sudo().render_template()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                requested_date = datetime.today().date()
                vals['name'] = self.env['ir.sequence'].next_by_code(self._name, requested_date) or '/'
        # Create the requisition
        return super(NotificationAwardLetter, self).create(vals_list)

    def action_send_email(self):
        self.ensure_one()

        # Get the email template
        template = self.env.ref('brac_procurement.notification_award_letter_email_template', raise_if_not_found=False)
        if not template:
            raise UserError("Email template not found!")

        responsible_emails = []
        if self.initiator and self.initiator.login:
            responsible_emails.append(self.initiator.login)

        # Make sure vendor_id and email exist
        if not self.vendor_id or not self.vendor_id.email:
            raise UserError("Vendor email address not found. Please check the vendor details.")

        # Prepare the context for the email compose wizard
        context = dict(self.env.context or {})
        context.update({
            'default_model': 'notification.award.letter',
            'default_res_ids': self.ids,
            'default_template_id': template.id,
            'default_composition_mode': 'comment',
            'default_email_cc': ','.join(responsible_emails),
            'default_email_layout_xmlid': "mail.mail_notification_layout_with_responsible_signature",
            'mark_rfq_as_sent': True,
            'default_partner_ids': [self.vendor_id.id],  # Link vendor partner to the email
            'default_email_to': self.vendor_id.email,  # Prefill “To” field with vendor email
        })

        # Define the action for opening the email compose wizard
        return {
            'name': 'Compose Email',
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'mail.compose.message',
            'views': [(self.env.ref('mail.email_compose_message_wizard_form').id, 'form')],
            'view_id': self.env.ref('mail.email_compose_message_wizard_form').id,
            'target': 'new',
            'context': context,
        }

    # Define a separate function to update the state after email is sent
    def mark_as_sent(self):
        """ Method to mark the document as sent by changing its state """
        self.ensure_one()
        self.state = 'accept'

    def action_send_rejection_email(self):
        """Send rejection email."""
        self.ensure_one()
        template = self.env.ref('brac_procurement.notification_rejection_letter_email_template')
        if not template:
            raise UserError("Rejection email template not found!")

        # Compose the context for the email compose wizard
        context = dict(self.env.context or {})
        context.update({
            'default_model': 'notification.award.letter',
            'default_res_ids': self.ids,
            'default_template_id': template.id,
            'default_composition_mode': 'comment',
            'default_email_layout_xmlid': "mail.mail_notification_layout_with_responsible_signature",
        })

        # Return the action for opening the email compose wizard
        return {
            'name': 'Compose Rejection Email',
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'mail.compose.message',
            'views': [(self.env.ref('mail.email_compose_message_wizard_form').id, 'form')],
            'view_id': self.env.ref('mail.email_compose_message_wizard_form').id,
            'target': 'new',
            'context': context,
        }

    """HTML template replace with dynamic value"""
    @api.onchange('noal_template_id')
    def render_template(self):
        """Method to extract placeholders, find corresponding field values, and replace them."""
        for record in self:
            noal_template = record.noal_template_id.noal_template or ""

            # Find all placeholders of the form {{object.field_name}} in the template
            placeholders = re.findall(r'{{\s*object\.(.*?)\s*}}', noal_template)

            # Iterate over placeholders and replace them with corresponding field values
            for placeholder in placeholders:
                # call function for get record field value
                field_value = utils.get_model_field_value(record, placeholder)

                # Replace the placeholder with the actual field value
                noal_template = noal_template.replace(f'{{{{object.{placeholder}}}}}', str(field_value))

            # Save the rendered template to the 'rendered_template' field
            record.template_doc = noal_template

    """HTML template replace with dynamic value"""


class NotificationAwardLetterLine(models.Model):
    _name = 'notification.award.letter.line'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'analytic.mixin']
    _description = 'Notification Award Letter Line'

    notification_aw_id = fields.Many2one(
        comodel_name='notification.award.letter',
        string="NOAL Ref", required=True,
        ondelete='restrict', index=True, copy=False
    )
    lot_number = fields.Char(string='Lot Number')
    lot_id = fields.Many2one(
        'request.for.quotation.line', string='LOT', domain="""[('id', 'in', rfq_line_ids)]"""
    )
    rfq_line_ids = fields.Binary(compute='compute_rfq_lines')
    rfq_id = fields.Many2one('request.for.quotation', related='notification_aw_id.rfq_id')
    product_id = fields.Many2one('product.product', string='Product', required=True, ondelete='restrict')
    product_uom_qty = fields.Float(string='Quantity', required=True, tracking=True)
    uom_id = fields.Many2one('uom.uom', string='UOM', store=True)
    price_unit = fields.Float(string='Unit Price', required=True, store=True)
    currency_id = fields.Many2one(
        'res.currency', string='Currency', required=True,
        default=lambda self: self._default_currency_id()
    )

    foreign_price_unit = fields.Float(string='Foreign Unit Price', required=True, tracking=True)
    foreign_price_unit_currency_id = fields.Many2one(
        'res.currency', string='Foreign Currency', tracking=True
    )

    subtotal = fields.Float(string='Subtotal', compute='_compute_subtotal', store=True)
    foreign_price_subtotal = fields.Float(string='Foreign Subtotal', default=0.0, tracking=True)
    # budget_code = fields.Many2one('crossovered.budget', string='Budget Code', auto_join=True)
    other_cost_name = fields.Char(string='Other Cost Name', tracking=True)
    other_cost = fields.Float(string="Other Cost", tracking=True)
    grand_total = fields.Float(
        string="Grand Total(subtotal+other cost)",
        compute='_compute_grand_total', tracking=True, store=True
    )
    remarks = fields.Text(translate=True)

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.lot_id.lot_number} - {rec.product_id.name}"

    @api.depends('rfq_id')
    def compute_rfq_lines(self):
        for rec in self:
            rec.rfq_line_ids = list(
                set(rec.rfq_id.line_ids.mapped('id')) -
                set(rec.notification_aw_id.line_ids.filtered(
                    lambda line: line.id != rec.id).mapped('lot_id.id'))
            )

    @api.onchange('lot_id')
    def get_line_data_from_rfq(self):
        for line in self:
            line.product_id = line.lot_id.product_id
            line.product_uom_qty = line.lot_id.product_uom_qty
            line.uom_id = line.lot_id.uom_id.id
            line.price_unit = line.lot_id.price_unit

    @api.depends('product_uom_qty', 'price_unit')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.product_uom_qty * line.price_unit

    @api.depends('subtotal', 'other_cost')
    def _compute_grand_total(self):
        for line in self:
            line.grand_total = line.subtotal + line.other_cost

    def _default_currency_id(self):
        return self.env.user.company_id.currency_id.id
