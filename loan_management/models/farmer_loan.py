from odoo import models, fields, api, _
from odoo.exceptions import UserError
from dateutil.relativedelta import relativedelta
from calendar import monthrange
from datetime import date, timedelta


class LoanManagement(models.Model):
    _name = 'loan.management'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Loan Management'
    _order = 'loan_date desc, id desc'

    name = fields.Char(string='Loan Reference', readonly=True, copy=False, default='New')
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center", default=lambda self: self.env.company)
    cc_code = fields.Char(string="CC Code", related='chilling_center_id.cc_code', store=True)
    area_id = fields.Many2one('area.area', string="Area", related='chilling_center_id.area_id', store=True)
    region_id = fields.Many2one('region.region', string="Region", related='area_id.region_id', store=True)
    company_id = fields.Many2one('res.company', string="Factory", tracking=True)
    loan_type = fields.Selection([('internal', 'Internal'), ('external', 'External')], string='Loan Type', tracking=True,
                                 default='internal')
    partner_id = fields.Many2one('res.partner', string="Farmer", tracking=True)
    description = fields.Text(string="Description", tracking=True)
    principle_amount = fields.Float(string="Principle Amount", tracking=True)
    installment_amount = fields.Float(string="Installment Amount", tracking=True)
    loan_date = fields.Date(string="Loan Date", tracking=True, default=fields.Date.context_today)
    bank_id = fields.Many2one('res.bank', string="Bank", tracking=True)
    branch_id = fields.Many2one('branch.configuration', string="Branch", domain="[('bank_id', '=', bank_id)]")
    routing_number = fields.Char(string="Routing Number", related='branch_id.routing_number', store=True)
    state = fields.Selection(
        [('draft', 'Draft'), ('in_progress', 'In Progress'), ('approve', 'Approve'),
         ('cancel', 'Cancel')], default='draft', tracking=True, string="Status")
    eligibility_status = fields.Selection([('eligible', 'Eligible'), ('not_eligible', 'Not Eligible')], string='Eligibility Status',
                                          default='not_eligible', tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                company = self.env['res.company'].sudo().browse(vals['chilling_center_id']) if vals.get(
                    'chilling_center_id') else self.env.company

                prefix = ''.join(word[0] for word in company.name.split() if word).upper()
                prefix += '-INT' if vals.get('loan_type') == 'internal' else '-EXT'

                seq = self.env['ir.sequence'].next_by_code('loan.management') or '000000'

                vals['name'] = f"{prefix}-LOAN-{seq}"

        return super().create(vals_list)

    def button_cancel(self):
        for rec in self:
            rec.state = 'cancel'

    def button_check_eligibility(self):
        for rec in self:
            partner = rec.partner_id

            if not partner:
                raise UserError(_("No farmer (producer) is selected!"))

            company = rec.chilling_center_id or self.env.company
            minimum_cattle = company.minimum_cattle
            minimum_number_of_milk_collections = company.minimum_number_of_milk_collections
            installment_multiplier = company.installment_multiplier

            if minimum_cattle == 0 or minimum_number_of_milk_collections == 0 or installment_multiplier == 0:
                raise UserError(
                    _("Please configure minimum cattle, minimum number of milk collections and installment multiplier for the chilling center!"))

            if partner.total_cows < minimum_cattle:
                rec.eligibility_status = 'not_eligible'
                rec.message_post(body=_("Eligibility check failed due to minimum cattle requirement not met!"))
                continue

            milk_lines = rec.partner_id.milk_collection_line_ids.filtered(
                lambda l: l.milk_collection_id.state == 'complete'
            )

            collection_days = len(set(milk_lines.mapped('milk_collection_id.date')))
            if collection_days < minimum_number_of_milk_collections:
                rec.eligibility_status = 'not_eligible'
                rec.message_post(
                    body=_("Eligibility check failed due to minimum number of milk collections requirement not met!"))
                continue

            today = date.today()
            week_start = today - timedelta(days=7)
            weekly_lines = milk_lines.filtered(
                lambda l: l.milk_collection_id.date and l.milk_collection_id.date >= week_start
            )
            weekly_amount = sum(weekly_lines.mapped('amount'))
            required_amount = rec.installment_amount * installment_multiplier

            if weekly_amount < required_amount:
                rec.eligibility_status = 'not_eligible'
                rec.message_post(
                    body=_("Eligibility check failed due to weekly milk collection amount requirement not met!"))
                continue

            rec.eligibility_status = 'eligible'
            rec.message_post(body=_("Eligibility check passed! Farmer is eligible for loan!"))
