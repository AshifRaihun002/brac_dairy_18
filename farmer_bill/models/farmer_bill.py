from odoo import models, fields, api, _
from odoo.exceptions import UserError
import logging
import re

_logger = logging.getLogger(__name__)


class FarmerBonusRange(models.Model):
    _inherit = 'bonus.time.range'

    purpose = fields.Selection(selection_add=[('farmer_bill', 'Farmer Bill')], ondelete={'farmer_bill': 'set default'})


class FarmerBill(models.Model):
    _name = 'farmer.bill'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Farmer Bill'
    _order = 'date desc'

    name = fields.Char(string='Name', required=True, copy=False, readonly=True, default='New')
    region_id = fields.Many2one('region.region', string='Region', required=True, tracking=True)
    area_id = fields.Many2one('area.area', string='Area', required=True, tracking=True)
    chilling_center_ids = fields.Many2many('res.company', string='Chilling Centers')
    date = fields.Date(string='Bill Creation Date', required=True, default=fields.Date.context_today, tracking=True)
    time_range_id = fields.Many2one('bonus.time.range', string='Time Range', required=True,
                                    domain="[('purpose', '=', 'farmer_bill'), '|', ('company_id', 'in', chilling_center_ids), ('company_id', '=', False)]")
    date_start = fields.Date(string='Start Date', related='time_range_id.date_start', store=True)
    date_end = fields.Date(string='End Date', related='time_range_id.date_end', store=True)
    farmer_bill_line_ids = fields.One2many('farmer.bill.line', 'farmer_bill_id', string='Farmer Bill Lines')
    state = fields.Selection([('draft', 'Draft'), ('pi_checked', 'PI Checked'), ('qty_checked', 'Quantity Checked'),
                              ('quality_checked', 'Quality Checked'), ('cc_checked', 'CC Checked'), ('approved', 'Ready for Payment'),
                              ('paid', 'Paid'), ('cancel', 'Cancelled')],
                             string='Status', default='draft', tracking=True)

    is_lines_generated = fields.Boolean(string='Lines Generated', default=False)
    has_failed_pi = fields.Boolean(string="Has Failed PI", compute="_compute_has_failed_pi", store=True)
    has_failed_qty = fields.Boolean(string="Has Failed Quantity", compute="_compute_has_failed_qty", store=True)
    has_failed_quality = fields.Boolean(string="Has Failed Quality", compute="_compute_has_failed_quality", store=True)
    is_bill_generated = fields.Boolean(string="Bill Generated", default=False)

    def button_cancel_bill(self):
        for rec in self:
            rec.state = 'cancel'

    def unlink(self):
        for rec in self:
            if rec.state not in ('draft', 'cancel'):
                raise UserError(_('Farmer Bill can only be deleted in draft and cancel stage!'))

        return super().unlink()

    def action_view_farmer_bill_lines(self):
        self.ensure_one()
        return {
            'name': _('Farmer Bill List'),
            'type': 'ir.actions.act_window',
            'view_mode': 'list',
            'res_model': 'farmer.bill.line',
            'view_id': self.env.ref('farmer_bill.view_farmer_wise_bill').id,
            'domain': [('farmer_bill_id', '=', self.id)],
            'context': {'create': False, 'delete': False, 'edit': False},
        }

    def button_generate_bill(self):
        self.ensure_one()

        AdditionDeduction = self.env['additional.addition.deduction'].sudo()
        LoanInstallment = self.env['loan.installment'].sudo()
        AccountMove = self.env['account.move'].sudo()
        ProducerServiceInstallment = self.env['producer.service.installment'].sudo()

        for line in self.farmer_bill_line_ids:
            line._generate_carrying_commission_incentive()
            add_ded_records = AdditionDeduction.search([
                ('producer_id', '=', line.producer_id.id),
                ('chilling_center_id', '=', line.chilling_center_id.id),
                ('date', '>=', self.date_start),
                ('date', '<=', self.date_end),
                ('state', '=', 'confirmed'),
                ('is_adjusted', '=', False),
                ('farmer_bill_line_id', '=', False),
                ('farmer_bill_id', '=', False),
                ('addition_type', '!=', 'ai_bill_incentive'),
            ])

            total_available = line.total_amount + line.carrying_cost_addition + line.commission_addition + line.ai_bill_incentive + line.milk_incentive

            if add_ded_records:
                other_add = sum(add_ded_records.filtered(
                    lambda r: r.type == 'addition' and r.addition_type == 'other_addition').mapped('amount'))
                other_ded = sum(add_ded_records.filtered(
                    lambda r: r.type == 'deduction' and r.deduction_type == 'other_deduction').mapped('amount'))

                total_available += other_add
                line.other_addition = other_add

                # Apply other deductions first -> Farhan
                apply_other_ded = min(other_ded, total_available)
                line.other_deduction = apply_other_ded
                total_available -= apply_other_ded

                applied_amount = apply_other_ded
                for rec in add_ded_records.filtered(
                        lambda r: r.type == 'deduction' and r.deduction_type == 'other_deduction'):
                    if applied_amount <= 0:
                        break
                    allocate = min(rec.amount, applied_amount)
                    rec.sudo().write({'farmer_bill_line_id': line.id, 'farmer_bill_id': self.id})
                    applied_amount -= allocate

                add_ded_records.filtered(lambda r: r.type == 'addition' and r.addition_type == 'other_addition').sudo().write(
                    {'farmer_bill_line_id': line.id, 'farmer_bill_id': self.id})

            # External and Internal Loans -> Farhan
            loan_installments = LoanInstallment.search([
                ('partner_id', '=', line.producer_id.id),
                ('chilling_center_id', '=', line.chilling_center_id.id),
                ('date', '<=', self.date_end),
                ('status', '!=', 'adjusted'),
            ], order='date asc')

            if loan_installments and total_available > 0:
                total_loan = sum(loan_installments.mapped('remaining_amount'))
                apply_loan = min(total_loan, total_available)
                line.loan_deduction = apply_loan
                total_available -= apply_loan

                for loan in loan_installments:
                    if apply_loan <= 0:
                        break
                    allocate = min(loan.remaining_amount, apply_loan)
                    loan.sudo().write({'farmer_bill_line_id': line.id, 'farmer_bill_id': self.id})
                    apply_loan -= allocate

            # Producer Services -> Farhan
            other_services = AccountMove.search([
                ('partner_id', '=', line.producer_id.id),
                ('is_producer_service', '=', True),
                ('producer_service_type', '!=', 'loan'),
                ('adjustment_type', '=', 'milk_bill'),
                ('date', '<=', self.date_end),
                ('state', '=', 'posted'),
                ('payment_state', 'in', ('not_paid', 'partial')),
                ('company_id', '=', line.chilling_center_id.id),
            ], order='date asc')

            service_map = {
                'passbook': 0.0,
                'cattle_feed': 0.0,
                'vaccine': 0.0,
                'milk_procurement_products': 0.0,
                'deworming': 0.0,
                'ai': 0.0,
                'medicine': 0.0
            }

            remaining_amount = total_available

            for move in other_services:
                if remaining_amount <= 0:
                    break
                amt_to_apply = min(move.amount_residual, remaining_amount)
                service_map[move.producer_service_type] += amt_to_apply
                remaining_amount -= amt_to_apply
                move.sudo().write({'farmer_bill_line_id': line.id, 'farmer_bill_id': self.id})

            line.passbook_deduction = service_map.get('passbook', 0.0)
            line.cattle_feed_deduction = service_map.get('cattle_feed', 0.0)
            line.vaccine_deduction = service_map.get('vaccine', 0.0)
            line.milk_procurement_products_deduction = service_map.get('milk_procurement_products', 0.0)
            line.deworming_deduction = service_map.get('deworming', 0.0)
            line.ai_deduction = service_map.get('ai', 0.0)
            line.medicine_deduction = service_map.get('medicine', 0.0)

            # Can Loan -> Farhan
            service_installments = ProducerServiceInstallment.search([
                ('partner_id', '=', line.producer_id.id),
                ('chilling_center_id', '=', line.chilling_center_id.id),
                ('producer_service_type', '=', 'loan'),
                ('date', '<=', self.date_end),
                ('status', '!=', 'adjusted'),
            ], order='date asc')

            if service_installments and total_available > 0:
                total_service_loan = sum(service_installments.mapped('amount'))
                apply_service_loan = min(total_service_loan, total_available)
                line.service_loan_deduction = apply_service_loan
                total_available -= apply_service_loan

                for rec in service_installments:
                    if apply_service_loan <= 0:
                        break
                    allocate = min(rec.amount, apply_service_loan)
                    rec.sudo().write({'farmer_bill_line_id': line.id, 'farmer_bill_id': self.id})
                    apply_service_loan -= allocate

        self.is_bill_generated = True
        self.message_post(body=_("Bill totals generated with detailed breakdown of additions and deductions!"))

    @api.depends('farmer_bill_line_ids.quality_checked')
    def _compute_has_failed_quality(self):
        for bill in self:
            bill.has_failed_quality = any(not line.quality_checked for line in bill.farmer_bill_line_ids)

    @api.depends('farmer_bill_line_ids.qty_checked')
    def _compute_has_failed_qty(self):
        for bill in self:
            bill.has_failed_qty = any(not line.qty_checked for line in bill.farmer_bill_line_ids)

    @api.depends('farmer_bill_line_ids.pi_checked')
    def _compute_has_failed_pi(self):
        for bill in self:
            bill.has_failed_pi = any(not line.pi_checked for line in bill.farmer_bill_line_ids)

    def action_recheck_failed_pi(self):
        self.ensure_one()
        failed_lines = self.farmer_bill_line_ids.filtered(lambda l: not l.pi_checked)
        if not failed_lines:
            raise UserError(_("No failed PI lines to re-check!"))

        for line in failed_lines:
            line.button_approve_pi()

        if all(self.farmer_bill_line_ids.mapped('pi_checked')):
            self.message_post(body=_(f"All failed PI checks have been re-checked by {self.env.user.name}!"))

    def action_recheck_failed_qty(self):
        self.ensure_one()
        failed_lines = self.farmer_bill_line_ids.filtered(lambda l: not l.qty_checked)
        if not failed_lines:
            raise UserError(_("No failed Quantity lines to re-check!"))

        for line in failed_lines:
            line.button_approve_qty()

        if all(self.farmer_bill_line_ids.mapped('qty_checked')):
            self.message_post(body=_(f"All failed Quantity checks have been re-checked by {self.env.user.name}!"))

    def action_recheck_failed_quality(self):
        self.ensure_one()
        failed_lines = self.farmer_bill_line_ids.filtered(lambda l: not l.quality_checked)
        if not failed_lines:
            raise UserError(_("No failed Quality lines to re-check!"))

        for line in failed_lines:
            line.button_approve_quality()

        if all(self.farmer_bill_line_ids.mapped('quality_checked')):
            self.message_post(body=_(f"All failed Quality checks have been re-checked by {self.env.user.name}!"))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _("New")) == _("New"):
                requested_date = vals.get('date')
                vals['name'] = self.env['ir.sequence'].next_by_code('farmer.bill',requested_date) or '/'

        return super(FarmerBill, self).create(vals_list)

    @api.constrains('region_id', 'area_id', 'time_range_id', 'chilling_center_ids')
    def _check_unique_bill(self):
        for rec in self:
            domain = [
                ('id', '!=', rec.id),
                ('region_id', '=', rec.region_id.id),
                ('area_id', '=', rec.area_id.id),
                ('time_range_id', '=', rec.time_range_id.id),
                ('chilling_center_ids', 'in', rec.chilling_center_ids.ids),
                ('state', '!=', 'cancel'),
            ]
            if self.sudo().search_count(domain):
                raise UserError(_(
                    "A Farmer Bill already exists for Region %s, Area %s, and Time Range %s."
                ) % (
                                          rec.region_id.display_name,
                                          rec.area_id.display_name,
                                          rec.time_range_id.display_name,
                                      ))

    def action_generate_bill_lines(self):
        self.ensure_one()
        FarmerLine = self.env['farmer.bill.line'].sudo()
        MilkLine = self.env['milk.collection.line'].sudo()

        if not self.date_start or not self.date_end:
            raise UserError(_("Please set a valid time range!"))

        self.farmer_bill_line_ids.unlink()

        for center in self.chilling_center_ids:
            producers = self.env['res.partner'].sudo().search([
                ('company_id', '=', center.id),
                ('active_status', '=', 'active'),
                '|', ('is_farmer', '=', True), ('is_society_manager', '=', True)
            ])
            for producer in producers:
                has_collection = MilkLine.search_count([
                    ('partner_id', '=', producer.id),
                    ('collection_date', '>=', self.date_start),
                    ('collection_date', '<=', self.date_end),
                    ('state', '=', 'complete'),
                    ('chilling_center_id', '=', center.id),
                ]) > 0

                if has_collection:
                    FarmerLine.create({
                        'farmer_bill_id': self.id,
                        'chilling_center_id': center.id,
                        'producer_id': producer.id,
                    })

        self.is_lines_generated = True

    def button_check_pi(self):
        self.ensure_one()
        MilkLine = self.env['milk.collection.line'].sudo()

        if not self.date_start or not self.date_end:
            raise UserError(_("Please set a valid time range!"))

        total_days = (self.date_end - self.date_start).days + 1

        for line in self.farmer_bill_line_ids:
            company = line.chilling_center_id or self.env.company
            min_absent = company.minimum_absent_days or 0

            collections = MilkLine.search([
                ('partner_id', '=', line.producer_id.id),
                ('collection_date', '>=', self.date_start),
                ('collection_date', '<=', self.date_end),
                ('state', '=', 'complete'),
                ('chilling_center_id', '=', line.chilling_center_id.id),
            ])
            collected_days = len(set(collections.mapped('collection_date')))
            absent_days = total_days - collected_days

            if absent_days >= min_absent:
                line.pi_checked = False
            else:
                line.pi_checked = True

        self.state = 'pi_checked'
        self.message_post(body=_("PI checked by %s") % self.env.user.name)

    def button_check_qty(self):
        self.ensure_one()
        MilkLine = self.env['milk.collection.line'].sudo()

        if not self.date_start or not self.date_end:
            raise UserError(_("Please set a valid time range!"))

        for line in self.farmer_bill_line_ids:
            company = line.chilling_center_id or self.env.company
            spike_threshold = company.qty_spike_threshold or 100
            drop_threshold = company.qty_drop_threshold or 50

            collections = MilkLine.search([
                ('partner_id', '=', line.producer_id.id),
                ('collection_date', '>=', self.date_start),
                ('collection_date', '<=', self.date_end),
                ('state', '=', 'complete'),
                ('chilling_center_id', '=', line.chilling_center_id.id),
            ])
            qty_list = collections.mapped('quantity')

            if not qty_list:
                line.qty_checked = False
                continue

            avg_qty = sum(qty_list) / len(qty_list)

            failed = False
            for q in qty_list:
                if avg_qty > 0:
                    if q > avg_qty * (1 + spike_threshold / 100.0):
                        failed = True
                        break
                    if q < avg_qty * (drop_threshold / 100.0):
                        failed = True
                        break

            line.qty_checked = not failed

        self.state = 'qty_checked'
        self.message_post(body=_("Quantity checked by %s") % self.env.user.name)

    def button_check_quality(self):
        self.ensure_one()
        MilkLine = self.env['milk.collection.line'].sudo()

        if not self.date_start or not self.date_end:
            raise UserError(_("Please set a valid time range!"))

        for line in self.farmer_bill_line_ids:
            company = line.chilling_center_id or self.env.company

            fat_spike = company.fat_spike_threshold or 100
            fat_drop = company.fat_drop_threshold or 50
            clr_spike = company.clr_spike_threshold or 100
            clr_drop = company.clr_drop_threshold or 50

            collections = MilkLine.search([
                ('partner_id', '=', line.producer_id.id),
                ('collection_date', '>=', self.date_start),
                ('collection_date', '<=', self.date_end),
                ('state', '=', 'complete'),
                ('chilling_center_id', '=', line.chilling_center_id.id),
            ])
            fat_list = collections.mapped('fat')
            clr_list = collections.mapped('clr')

            avg_fat = sum(fat_list) / len(fat_list) if fat_list else 0
            avg_clr = sum(clr_list) / len(clr_list) if clr_list else 0

            failed = False

            for f in fat_list:
                if avg_fat > 0:
                    if f > avg_fat * (1 + fat_spike / 100.0):
                        failed = True
                        break
                    if f < avg_fat * (fat_drop / 100.0):
                        failed = True
                        break

            for c in clr_list:
                if avg_clr > 0:
                    if c > avg_clr * (1 + clr_spike / 100.0):
                        failed = True
                        break
                    if c < avg_clr * (clr_drop / 100.0):
                        failed = True
                        break

            line.quality_checked = not failed

        self.state = 'quality_checked'
        self.message_post(body=_("Quality checked by %s") % self.env.user.name)

    def action_check_chilling_centers(self):
        self.ensure_one()

        if not self.farmer_bill_line_ids:
            raise UserError(_("No farmer bills found. Please generate lines first!"))

        line_centers = set(self.farmer_bill_line_ids.mapped('chilling_center_id.id'))

        selected_centers = set(self.chilling_center_ids.ids)

        if line_centers != selected_centers:
            raise UserError(_(
                "Mismatch in chilling centers!\n\n"
                "Selected chilling centers: %s\n"
                "Generated line chilling centers: %s"
            ) % (
                                ", ".join(self.chilling_center_ids.mapped("name")),
                                ", ".join(self.farmer_bill_line_ids.mapped("chilling_center_id.name"))
                            ))

        self.state = 'cc_checked'
        self.message_post(body=_("Chilling Center check passed successfully! Done by %s") % self.env.user.name)

    def button_approve_bill(self):
        self.ensure_one()

        for line in self.farmer_bill_line_ids:
            available_loan = line.loan_deduction
            if available_loan > 0:
                installments = line.loan_installment_ids.filtered(lambda l: l.status != 'adjusted')
                sorted_installments = installments.sorted(lambda l: l.date)

                for loan in sorted_installments:
                    if available_loan <= 0:
                        break

                    allocate = min(loan.remaining_amount, available_loan)
                    loan._adjust_single_installment(allocate)

                    available_loan -= allocate

            available_service_loan = line.service_loan_deduction
            if available_service_loan > 0:
                service_loan_installments = line.service_installment_ids.filtered(lambda s: s.status != 'adjusted')
                sorted_service_loan_installments = service_loan_installments.sorted(lambda s: s.date)

                for s_loan in sorted_service_loan_installments:
                    if available_service_loan <= 0:
                        break

                    allocate = min(s_loan.remaining_amount, available_service_loan)
                    s_loan.action_adjust(allocate)

                    available_service_loan -= allocate

            available_service_cash = (
                    line.passbook_deduction +
                    line.cattle_feed_deduction +
                    line.vaccine_deduction +
                    line.milk_procurement_products_deduction +
                    line.deworming_deduction +
                    line.ai_deduction +
                    line.medicine_deduction
            )

            if available_service_cash > 0:
                service_cash_moves = line.service_cash_order_ids.filtered(
                    lambda m: m.is_producer_service
                              and m.producer_service_type != 'loan'
                              and m.adjustment_type == 'milk_bill'
                              and m.payment_state in ('partial', 'not_paid')
                )
                sorted_service_cash_moves = service_cash_moves.sorted(lambda m: m.date)

                for move in sorted_service_cash_moves:
                    if available_service_cash <= 0:
                        break

                    allocate = min(move.amount_residual, available_service_cash)
                    move.action_adjust_producer_service_partial(allocate)

                    available_service_cash -= allocate

            for add_ded in line.add_deduction_ids.filtered(lambda a: a.state == 'confirmed' and not a.is_adjusted):
                add_ded.action_adjust()

            if line.chilling_center_id.is_sms_active:
                try:
                    line._send_sms()
                except Exception as e:
                    _logger.error(e)

        self.state = 'approved'
        self.message_post(body=_("All adjustments have been processed for Farmer Bill %s.") % self.name)


class FarmerBillLine(models.Model):
    _name = 'farmer.bill.line'
    _description = 'Farmer Bill Line'
    _order = 'pi_checked, qty_checked, quality_checked, id'


    name = fields.Char(string='Reference', required=True, copy=False, readonly=True, default='New')
    farmer_bill_id = fields.Many2one('farmer.bill', string='Farmer Bill', ondelete='cascade')
    producer_id = fields.Many2one('res.partner', string='Producer', required=True,
                                  domain="[('active_status', '=', 'active')]")
    producer_code = fields.Char(string='System Code', related='producer_id.producer_code', readonly=True)
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center", domain="[('is_chilling_center', '=', True)]")
    cc_code = fields.Char(string='Chilling Center Code', related='chilling_center_id.cc_code', readonly=True)
    total_milk_qty = fields.Float(string="Total Milk Quantity", compute="_compute_totals", store=True,
                                  help="Total Milk Quantity in this billing period")
    total_bonus = fields.Float(string="Total Bonus", compute="_compute_totals", store=True,
                               help="Total Bonus in this billing period")
    total_amount = fields.Float(string="Total Amount", compute="_compute_totals", store=True,
                                help="Total Raw Milk Amount in this billing period")
    pi_checked = fields.Boolean(string='PI Checked', default=False)
    qty_checked = fields.Boolean(string='Quantity Checked', default=False)
    quality_checked = fields.Boolean(string='Quality Checked', default=False)

    carrying_cost_addition = fields.Float(string="Carrying Cost Addition", default=0.0, compute="_compute_totals", store=True)
    commission_addition = fields.Float(string="Commission Addition", default=0.0, compute="_compute_totals", store=True)
    incentive_addition = fields.Float(string="Milk Purchase Incentive Addition", default=0.0) # not using after first training
    ai_bill_incentive = fields.Float(string="AI Bill Incentive", default=0.0)
    milk_incentive = fields.Float(string="Milk Incentive", default=0.0)
    other_addition = fields.Float(string="Other Additions", default=0.0)

    loan_deduction = fields.Float(string="Loan Deduction", default=0.0)

    service_cash_deduction = fields.Float(string="Service (Cash) Deduction", default=0.0) # not using after first training

    passbook_deduction = fields.Float(string="Passbook Deduction", default=0.0)
    cattle_feed_deduction = fields.Float(string="Cattle Feed Deduction", default=0.0)
    vaccine_deduction = fields.Float(string="Vaccine Deduction", default=0.0)
    milk_procurement_products_deduction = fields.Float(string="Milk Procurement Products Deduction", default=0.0)
    deworming_deduction = fields.Float(string="Deworming Deduction", default=0.0)
    ai_deduction = fields.Float(string="AI Deduction", default=0.0)
    medicine_deduction = fields.Float(string="Medicine Deduction", default=0.0)

    service_loan_deduction = fields.Float(string="Can Loan Deduction", default=0.0)
    other_deduction = fields.Float(string="Other Deductions", default=0.0)


    total_addition = fields.Float(string="Total Additions", default=0.0, compute="_compute_total_addition", store=True)
    total_deduction = fields.Float(string="Total Deductions", default=0.0, compute="_compute_total_deduction", store=True)


    net_payable = fields.Float(string="Net Payable", compute="_compute_net_payable", store=True, default=0.0)


    #One2many fields for adjustment
    service_installment_ids = fields.One2many('producer.service.installment', 'farmer_bill_line_id',
                                              string="Service Installments") # can loan

    service_cash_order_ids = fields.One2many('account.move','farmer_bill_line_id', string="Service Cash Orders") # producer services

    loan_installment_ids = fields.One2many('loan.installment','farmer_bill_line_id',string="Loan Installments") # internal, external loan

    add_deduction_ids = fields.One2many('additional.addition.deduction', 'farmer_bill_line_id', string="Additions/Deductions") # other addition, deduction

    remarks = fields.Text(string="Remarks")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                prefix = ""
                if vals.get('chilling_center_id'):
                    company = self.env['res.company'].sudo().browse(vals['chilling_center_id'])
                    if company and company.name:
                        prefix = ''.join(word[0].upper() for word in company.name.split() if word)

                producer_name = ""
                if vals.get('producer_id'):
                    partner = self.env['res.partner'].browse(vals['producer_id'])
                    producer_name = partner.name or ""

                seq = self.env['ir.sequence'].next_by_code('farmer.bill.line') or '000000'

                vals['name'] = f"{prefix}-{producer_name}-BILL-{seq}"

        return super(FarmerBillLine, self).create(vals_list)


    @api.depends('total_amount', 'total_addition', 'total_deduction')
    def _compute_net_payable(self):
        for line in self:
            line.net_payable = (
                        (line.total_amount or 0.0) + (line.total_addition or 0.0) - (line.total_deduction or 0.0))

    def button_approve_pi(self):
        for rec in self:
            rec.pi_checked = True

    def button_approve_qty(self):
        for rec in self:
            rec.qty_checked = True

    def button_approve_quality(self):
        for rec in self:
            rec.quality_checked = True

    @api.depends('producer_id', 'farmer_bill_id.date_start', 'farmer_bill_id.date_end')
    def _compute_totals(self):
        MilkLine = self.env['milk.collection.line'].sudo()
        for line in self:
            qty = bonus = amt = carrying = commission = 0.0
            if line.producer_id and line.farmer_bill_id.date_start and line.farmer_bill_id.date_end:
                records = MilkLine.search([
                    ('partner_id', '=', line.producer_id.id),
                    ('collection_date', '>=', line.farmer_bill_id.date_start),
                    ('collection_date', '<=', line.farmer_bill_id.date_end),
                    ('state', '=', 'complete')
                ])
                qty = sum(records.mapped('quantity'))
                bonus = sum(records.mapped('bonus_amount'))
                amt = sum(records.mapped('amount'))
                carrying = sum(records.mapped('carrying_amount'))
                commission = sum(records.mapped('commission_amount'))

            line.total_milk_qty = qty
            line.total_bonus = bonus
            line.total_amount = amt
            line.carrying_cost_addition = carrying
            line.commission_addition = commission

    def _generate_carrying_commission_incentive(self):
        Incentive = self.env['additional.addition.deduction'].sudo()
        MilkIncentive = self.env['milk.incentive.line'].sudo()
        for line in self:
            if line.producer_id and line.farmer_bill_id.date_start and line.farmer_bill_id.date_end:
                incentives = Incentive.search([
                    ('producer_id', '=', line.producer_id.id),
                    ('chilling_center_id', '=', line.chilling_center_id.id),
                    ('date', '>=', line.farmer_bill_id.date_start),
                    ('date', '<=', line.farmer_bill_id.date_end),
                    ('state', '=', 'confirmed'),
                    ('type', '=', 'addition'),
                    ('addition_type', '=', 'ai_bill_incentive')
                ])
                if incentives:
                    line.ai_bill_incentive = sum(incentives.mapped('amount'))

                milk_incentives = MilkIncentive.search([
                    ('partner_id', '=', line.producer_id.id),
                    ('company_id', '=', line.chilling_center_id.id),
                    ('incentive_id.date', '>=', line.farmer_bill_id.date_start),
                    ('incentive_id.date', '<=', line.farmer_bill_id.date_end),
                    ('state', '=', 'confirm'),
                ])
                if milk_incentives:
                    line.milk_incentive = sum(milk_incentives.mapped('amount'))

    @api.depends('carrying_cost_addition', 'commission_addition', 'ai_bill_incentive', 'other_addition', 'milk_incentive')
    def _compute_total_addition(self):
        for line in self:
            line.total_addition = line.carrying_cost_addition + line.commission_addition + line.ai_bill_incentive + line.other_addition + line.milk_incentive

    @api.depends('loan_deduction', 'other_deduction', 'passbook_deduction', 'cattle_feed_deduction', 'vaccine_deduction',
                 'milk_procurement_products_deduction', 'deworming_deduction', 'ai_deduction', 'medicine_deduction',
                 'service_loan_deduction')
    def _compute_total_deduction(self):
        for line in self:
            line.total_deduction = (line.loan_deduction + line.other_deduction + line.passbook_deduction +
                                    line.cattle_feed_deduction + line.vaccine_deduction +
                                    line.milk_procurement_products_deduction + line.deworming_deduction +
                                    line.ai_deduction + line.medicine_deduction + line.service_loan_deduction)


    def action_view_milk_collection_line(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Milk Collection List',
            'res_model': 'milk.collection.line',
            'view_mode': 'list',
            'views': [(self.env.ref('milk_collection.view_milk_collection_line_list').id, 'list')],
            'domain': [('partner_id', '=', self.producer_id.id),
                       ('collection_date', '>=', self.farmer_bill_id.date_start),
                       ('collection_date', '<=', self.farmer_bill_id.date_end),
                       ('state', '=', 'complete')],
            'target': 'new',
            'context': {'create': False, 'delete': False, 'edit': False},
        }

    def action_view_additions(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Additions',
            'view_mode': 'list',
            'res_model': 'farmer.bill.line',
            'views': [(self.env.ref('farmer_bill.view_farmer_bill_line_addition_list').id, 'list')],
            'domain': [
                ('id', '=', self.id)
            ],
            'context': {'create': False, 'delete': False, 'edit': False},
            'target': 'new',
        }

    def action_view_deductions(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Deductions',
            'view_mode': 'list',
            'res_model': 'farmer.bill.line',
            'views': [(self.env.ref('farmer_bill.view_farmer_bill_line_deduction_list').id, 'list')],
            'domain': [
                ('id', '=', self.id)
            ],
            'context': {'create': False, 'delete': False, 'edit': False},
            'target': 'new',
        }

    def _send_sms(self):
        for record in self:
            raw_mobile = record.producer_id.mobile or record.producer_id.phone or ""
            clean_mobile = re.sub(r'\D', '', raw_mobile)

            sms = self.env['bdfp.sms.tracker'].sudo().create(
                {
                    'partner_id': record.producer_id.id,
                    'mobile': clean_mobile,
                    'message': f'Hello {record.producer_id.name}, Your Milk Bill has been generated successfully. Milk Amount: {record.total_amount},'
                               f'Total Deduction: {record.total_deduction}, Total Addition: {record.total_addition} '
                               f'and Net Bill: {record.net_payable}. \n'
                               f'Thank you for being with BRAC Dairy!'
                }
            )

            try:
                sms.sudo().send_sms()
            except Exception as e:
                _logger.error(e)


class MilkCollection(models.Model):
    _inherit = 'milk.collection'

    @api.constrains('date')
    def _check_milk_bill_date(self):
        for record in self:
            if record.date:
                existing_bill = self.env['farmer.bill'].sudo().search([
                    ('date_start', '<=', record.date),
                    ('date_end', '>=', record.date),
                    ('chilling_center_ids', 'in', record.chilling_center_id.id),
                    ('state', 'in', ('approved', 'paid'))
                ], limit=1)

                if existing_bill:
                    raise UserError(_(
                        "Milk collection on %s is not allowed because it falls within a farmer bill (%s)!") %
                                    (record.date.strftime('%d-%m-%Y'), existing_bill.name))