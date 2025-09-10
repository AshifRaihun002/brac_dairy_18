from datetime import datetime
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class BracTermsCondition(models.Model):
    _name = 'brac.terms.condition'
    _inherit = ['mail.thread']
    _description = 'Brac Terms And Condition'

    name = fields.Char(string='Reference', required=True, copy=False, tracking=True, default='/')
    company_id = fields.Many2one('res.company', string='Select Company')
    subject = fields.Char(string='Report Subject')
    body = fields.Text(string='Report body')
    assign_user_id = fields.Many2many('hr.employee', string='Assign Employee')
    brac_terms_condition = fields.Html(
        'Terms And Conditions',
        help="This field is used to set company terms and conditions",
        store=True
    )
    terms_type = fields.Selection(
        [
            ('quotation_method', 'Quotation Method'),
            ('framework_purchase', 'Framework Purchase'),
            ('direct_purchase', 'Direct Purchase'),
            ('ltm', 'LTM'),
            ('dp-ss', 'DP-SS'),
            ('otm', 'OTM'),
        ],
        default='ltm', string="Term And Condition Type", required=True
    )

    @api.constrains('assign_user_id')
    def _check_many2many_field_items(self):
        for rec in self:
            if len(rec.assign_user_id) > 2:
                raise ValidationError(_("You can not assign more than two employee"))


class PerformanceSecurityTemplate(models.Model):
    _name = 'performance.security.template'
    _inherit = ['mail.thread']
    _description = 'Brac Performance Security Template'

    name = fields.Char(string='Reference', required=True, copy=False, tracking=True, default='/')
    company_id = fields.Many2one('res.company', string='Select Company')
    performace_security_template = fields.Html(
        'Performance Security Template',
        help="This field is used to set Performance Security Template",
        store=True
    )


class FrameWorkTemplate(models.Model):
    _name = 'framework.template'
    _inherit = ['mail.thread']
    _description = 'Brac Framework Template'

    name = fields.Char(string='Reference', required=True, copy=False, tracking=True, default='/')
    company_id = fields.Many2one('res.company', string='Select Company')
    framework_template = fields.Html(
        'Framework Template',
        help="This field is used to set Framework Template",
        store=True
    )


class PurchaseTermsTemplate(models.Model):
    _name = 'po.terms.condition'
    _inherit = ['mail.thread']
    _description = 'Purchase Terms And Condition Template'

    name = fields.Char(string='Reference', required=True, copy=False, tracking=True, default='/')
    company_id = fields.Many2one('res.company', string='Select Company')
    assign_employee_ids = fields.Many2many('hr.employee', string='Assign Employee')
    purchase_terms_condition = fields.Html(
        'Purchase Terms & Condition',
        help="This field is used to set Purchase Order Template",
        store=True
    )

    @api.constrains('assign_employee_ids')
    def _check_many2many_field_items(self):
        for rec in self:
            if len(rec.assign_employee_ids) > 2:
                raise ValidationError(_("You can not assign more than two employee"))


class SingleSourceTemplate(models.Model):
    _name = 'ssdp.template'
    _inherit = ['mail.thread']
    _description = 'Single Source Template'

    name = fields.Char(string='Reference', required=True, copy=False, tracking=True, default='/')
    company_id = fields.Many2one('res.company', string='Select Company')
    single_source_template = fields.Html(
        'Single Source Template',
        help="This field is used to single source Template",
        store=True
    )
    justification_document = fields.Html(
        'Single Source Justification Documents',
        help="This field is used to Justification Template",
        store=True
    )