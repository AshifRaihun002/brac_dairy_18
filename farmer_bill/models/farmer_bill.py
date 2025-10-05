from odoo import models, fields, api, _
from odoo.exceptions import UserError


class FarmerBonusRange(models.Model):
    _inherit = 'bonus.time.range'

    purpose = fields.Selection(selection_add=[('farmer_bill', 'Farmer Bill')], ondelete={'farmer_bill': 'set default'})


class FarmerBill(models.Model):
    _name = 'farmer.bill'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Farmer Bill'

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
            'view_mode': 'list,form',
            'res_model': 'farmer.bill.line',
            # 'views': [(self.env.ref('farmer_bill.view_farmer_wise_bill').id, 'list')],
            'domain': [('farmer_bill_id', '=', self.id)],
            'context': {'create': False, 'delete': False, 'edit': False},
        }

    def button_generate_bill(self):
        self.ensure_one()

        AdditionDeduction = self.env['additional.addition.deduction'].sudo()
        LoanInstallment = self.env['loan.installment'].sudo()
        SaleOrder = self.env['sale.order'].sudo()
        AccountMove = self.env['account.move'].sudo()
        ProducerServiceInstallment = self.env['producer.service.installment'].sudo()

        for line in self.farmer_bill_line_ids:
            company = line.chilling_center_id or self.env.company

            add_ded_records = AdditionDeduction.search([
                ('producer_id', '=', line.producer_id.id),
                ('chilling_center_id', '=', line.chilling_center_id.id),
                ('date', '>=', self.date_start),
                ('date', '<=', self.date_end),
                ('state', '=', 'confirmed'),
                ('is_adjusted', '=', False),
                ('farmer_bill_line_id', '=', False),
                ('farmer_bill_id', '=', False)
            ])

            other_add = sum(add_ded_records.filtered(lambda r: r.type == 'addition' and r.addition_type == 'other_addition').mapped('amount'))
            ai_bill_incentive = sum(add_ded_records.filtered(lambda r: r.type == 'addition' and r.addition_type == 'ai_bill_incentive').mapped('amount'))
            other_ded = sum(add_ded_records.filtered(lambda r: r.type == 'deduction' and r.deduction_type == 'other_deduction').mapped('amount'))

            if add_ded_records:
                add_ded_records.sudo().write({'farmer_bill_line_id': line.id, 'farmer_bill_id': self.id})

            qty = line.total_milk_qty
            carrying_cost_add = qty * company.carrying_cost
            commission_add = qty * company.commission
            incentive_add = qty * company.milk_purchase_incentive

            loan_installments = LoanInstallment.search([
                ('partner_id', '=', line.producer_id.id),
                ('chilling_center_id', '=', line.chilling_center_id.id),
                ('date', '>=', self.date_start),
                ('date', '<=', self.date_end),
                ('status', '=', 'not_adjusted'),
                ('farmer_bill_line_id', '=', False),
                ('farmer_bill_id', '=', False),
                ('adjust_with_bill', '=', True)
            ])
            if loan_installments:
                loan_installments.sudo().write({'farmer_bill_line_id': line.id, 'farmer_bill_id': self.id})
            loan_ded = sum(loan_installments.mapped('amount'))

            service_orders = AccountMove.search([
                ('partner_id', '=', line.producer_id.id),
                ('is_producer_service', '=', True),
                ('is_adjusted_with_bill', '=', False),
                ('producer_service_type', '=', 'cash'),
                ('date', '>=', self.date_start),
                ('date', '<=', self.date_end),
                ('state', '=', 'posted'),
                ('company_id', '=', line.chilling_center_id.id),
                ('farmer_bill_line_id', '=', False),
                ('farmer_bill_id', '=', False),
            ])
            cash_ded = sum(service_orders.mapped('amount_total'))
            if service_orders:
                service_orders.sudo().write({'farmer_bill_line_id': line.id, 'farmer_bill_id': self.id})

            service_installments = ProducerServiceInstallment.search([
                ('partner_id', '=', line.producer_id.id),
                ('chilling_center_id', '=', line.chilling_center_id.id),
                ('producer_service_type', '=', 'loan'),
                ('date', '>=', self.date_start),
                ('date', '<=', self.date_end),
                ('status', '=', 'not_adjusted'),
                ('farmer_bill_line_id', '=', False),
                ('farmer_bill_id', '=', False),
            ])
            loan_service_ded = sum(service_installments.mapped('amount'))

            if service_installments:
                service_installments.sudo().write({'farmer_bill_line_id': line.id, 'farmer_bill_id': self.id})

            total_add = carrying_cost_add + commission_add + incentive_add + other_add + ai_bill_incentive
            total_ded = loan_ded + cash_ded + loan_service_ded + other_ded

            line.carrying_cost_addition = carrying_cost_add
            line.commission_addition = commission_add
            line.incentive_addition = incentive_add
            line.ai_bill_incentive = ai_bill_incentive
            line.other_addition = other_add

            line.loan_deduction = loan_ded
            line.service_cash_deduction = cash_ded
            line.service_loan_deduction = loan_service_ded
            line.other_deduction = other_ded

            line.total_addition = total_add
            line.total_deduction = total_ded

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

            region_id = vals.get('region_id')
            area_id = vals.get('area_id')
            time_range_id = vals.get('time_range_id')

            domain = [
                ('region_id', '=', region_id),
                ('area_id', '=', area_id),
                ('time_range_id', '=', time_range_id),
                ('state', '!=', 'cancel'),
            ]

            existing_bill = self.env['farmer.bill'].sudo().search(domain, limit=1)
            if existing_bill:
                raise UserError(_(
                    "A Farmer Bill already exists for Region: %s, Area: %s, and Time Range: %s. "
                    "Please cancel the existing bill before creating a new one."
                ) % (
                                    self.env['region.region'].browse(region_id).display_name,
                                    self.env['area.area'].browse(area_id).display_name,
                                    self.env['bonus.time.range'].browse(time_range_id).display_name,
                                ))

        return super(FarmerBill, self).create(vals_list)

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
            for loan in line.loan_installment_ids.filtered(lambda l: l.status == 'not_adjusted'):
                loan._adjust_single_installment()

            for service_loan in line.service_installment_ids.filtered(lambda s: s.status == 'not_adjusted'):
                service_loan.action_adjust()

            for service_cash in line.service_cash_order_ids.filtered(
                    lambda m: not m.is_adjusted_with_bill and m.is_producer_service and m.producer_service_type == 'cash'
            ):
                service_cash.action_adjust_producer_service()

            for add_ded in line.add_deduction_ids.filtered(lambda a: a.state == 'confirmed' and not a.is_adjusted):
                add_ded.action_adjust()

            line._create_incentive_move()

        self.state = 'approved'
        self.message_post(body=_("All adjustments have been processed for Farmer Bill %s.") % self.name)

    # def button_make_payment(self):
    #     pass


class FarmerBillLine(models.Model):
    _name = 'farmer.bill.line'
    _description = 'Farmer Bill Line'


    name = fields.Char(string='Reference', required=True, copy=False, readonly=True, default='New')
    farmer_bill_id = fields.Many2one('farmer.bill', string='Farmer Bill', ondelete='cascade')
    producer_id = fields.Many2one('res.partner', string='Producer', required=True,
                                  domain="[('active_status', '=', 'active')]")
    producer_code = fields.Char(string='Producer Code', related='producer_id.producer_code', readonly=True)
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center", domain="[('is_chilling_center', '=', True)]")
    cc_code = fields.Char(string='Chilling Center Code', related='chilling_center_id.cc_code', readonly=True)
    total_milk_qty = fields.Float(string="Total Milk Quantity", compute="_compute_totals", store=True,
                                  help="Total Milk Quantity in this billing period")
    total_bonus = fields.Float(string="Total Bonus", compute="_compute_totals", store=True,
                               help="Total Bonus in this billing period")
    total_amount = fields.Float(string="Total Amount", compute="_compute_totals", store=True,
                                help="Total Amount in this billing period")
    pi_checked = fields.Boolean(string='PI Checked', default=False)
    qty_checked = fields.Boolean(string='Quantity Checked', default=False)
    quality_checked = fields.Boolean(string='Quality Checked', default=False)

    carrying_cost_addition = fields.Float(string="Carrying Cost Addition", default=0.0)
    commission_addition = fields.Float(string="Commission Addition", default=0.0)
    incentive_addition = fields.Float(string="Milk Purchase Incentive Addition", default=0.0)
    ai_bill_incentive = fields.Float(string="AI Bill Incentive", default=0.0)
    other_addition = fields.Float(string="Other Additions", default=0.0)

    loan_deduction = fields.Float(string="Loan Deduction", default=0.0)
    service_cash_deduction = fields.Float(string="Service (Cash) Deduction", default=0.0)
    service_loan_deduction = fields.Float(string="Service (Loan) Deduction", default=0.0)
    other_deduction = fields.Float(string="Other Deductions", default=0.0)

    total_addition = fields.Float(string="Total Additions", default=0.0)
    total_deduction = fields.Float(string="Total Deductions", default=0.0)

    net_payable = fields.Float(string="Net Payable", compute="_compute_net_payable", store=True, default=0.0)
    service_installment_ids = fields.One2many('producer.service.installment', 'farmer_bill_line_id',
                                              string="Service Installments")
    service_cash_order_ids = fields.One2many('account.move','farmer_bill_line_id', string="Service Cash Orders")
    loan_installment_ids = fields.One2many('loan.installment','farmer_bill_line_id',string="Loan Installments")
    add_deduction_ids = fields.One2many('additional.addition.deduction', 'farmer_bill_line_id', string="Additions/Deductions")
    incentive_addition_move_id = fields.Many2one('account.move', string="Incentive Journal Entry", readonly=True)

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
            qty = bonus = amt = 0.0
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
            line.total_milk_qty = qty
            line.total_bonus = bonus
            line.total_amount = amt

    def _create_incentive_move(self):
        self.ensure_one()

        total_incentives = (self.carrying_cost_addition or 0.0) + (self.commission_addition or 0.0) + (self.incentive_addition or 0.0)

        company = self.chilling_center_id or self.env.company

        if not company.addition_account_id or not company.addition_deduction_journal_id:
            raise UserError(_("Please configure Addition Journal and Account for %s!") % company.name)

        move = self.env['account.move'].sudo().create({
            'date': self.farmer_bill_id.date or fields.Date.context_today(self),
            'journal_id': company.addition_deduction_journal_id.id,
            'ref': f"Farmer Incentive Additions - {self.producer_id.name} ({self.farmer_bill_id.name})",
            'company_id': company.id,
            'farmer_bill_id': self.farmer_bill_id.id,
            'farmer_bill_line_adjustment_id': self.id,
            'line_ids': [
                (0, 0, {
                    'account_id': self.producer_id.property_account_payable_id.id,
                    'partner_id': self.producer_id.id,
                    'credit': total_incentives,
                    'debit': 0,
                    'company_id': company.id,
                    'name': f"Incentive additions for {self.producer_id.name}",
                }),
                (0, 0, {
                    'account_id': company.addition_account_id.id,
                    'debit': total_incentives,
                    'credit': 0,
                    'company_id': company.id,
                    'name': f"Incentive additions for {self.producer_id.name}",
                }),
            ]
        })
        move.sudo().action_post()

        self.incentive_addition_move_id = move.id
