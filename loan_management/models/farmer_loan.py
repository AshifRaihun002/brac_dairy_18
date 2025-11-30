from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from dateutil.relativedelta import relativedelta
from calendar import monthrange
from datetime import date, timedelta
import calendar


class LoanManagement(models.Model):
    _name = 'loan.management'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Loan Management'
    _order = 'loan_date desc, id desc'

    name = fields.Char(string='Loan Reference', readonly=True, copy=False, default='New')
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center", default=lambda self: self.env.company,
                                         domain="[('is_chilling_center', '=', True)]")
    cc_code = fields.Char(string="CC Code", related='chilling_center_id.cc_code', store=True)
    area_id = fields.Many2one('area.area', string="Area", related='chilling_center_id.area_id', store=True)
    region_id = fields.Many2one('region.region', string="Region", related='area_id.region_id', store=True)
    company_id = fields.Many2one('res.company', string="Factory", tracking=True)
    loan_type = fields.Selection([('internal', 'Internal'), ('external', 'External')], string='Loan Type', tracking=True)
    partner_id = fields.Many2one('res.partner', string="Farmer", tracking=True)
    description = fields.Text(string="Description", tracking=True)
    principle_amount = fields.Float(string="Principal Amount", tracking=True)
    installment_amount = fields.Float(string="Installment Amount", tracking=True, compute="_compute_installment_amount",
                                      store=True, readonly=False)
    loan_date = fields.Date(string="Loan Request Date", tracking=True, default=fields.Date.context_today)
    bank_id = fields.Many2one('res.bank', string="Bank", tracking=True)
    branch_id = fields.Many2one('branch.configuration', string="Branch", domain="[('bank_id', '=', bank_id)]")
    routing_number = fields.Char(string="Routing Number", related='branch_id.routing_number', store=True)
    state = fields.Selection(
        [('draft', 'Draft'), ('in_progress', 'In Progress'), ('approve', 'Approve'), ('disburse', 'Disbursed'),
         ('cancel', 'Cancel')], default='draft', tracking=True, string="Status")
    eligibility_status = fields.Selection([('eligible', 'Eligible'), ('not_eligible', 'Not Eligible')], string='Eligibility Status',
                                          default='not_eligible', tracking=True)
    is_eligibility_checked = fields.Boolean(string="Is Eligibility Checked", default=False)
    loan_period = fields.Float(string="Loan Period (In Months)", tracking=True)
    receiving_bank_journal_id = fields.Many2one('account.journal', string='Journal',
                                                domain="[('type', 'in', ('bank', 'cash')), '|', ('company_id', '=', False), ('company_id', '=', chilling_center_id)]")
    payment_move_id = fields.Many2one('account.move', string='Payment Journal Entry')
    disburse_date = fields.Date(string="Disburse Date", tracking=True)
    interest_rate = fields.Float(string="Interest Rate", tracking=True)
    total_amount = fields.Float(string="Total Amount", compute="_compute_total_amount", store=True)
    total_interest = fields.Float(string="Total Interest", compute="_compute_total_amount", store=True)
    is_approved = fields.Boolean(string="Is Approved", default=False)
    approval_history_line_ids = fields.One2many('loan.approval.history', 'loan_management_id', string="Loan Approval History")
    approval_stage_id = fields.Many2one(
        'approval.line',
        string="Approval Stage",
        compute="_compute_approval_stage",
        store=True,
        domain="[('config_id.approval_type', '=', loan_type), '|', ('config_id.company_id', '=', chilling_center_id), ('config_id.company_id', '=', False)]",
        readonly=True,
        copy=False,
        help="Current approval stage."
    )
    loan_installment_line_ids = fields.One2many('loan.installment', 'loan_management_id', string="Loan Installments")
    installment_start_date = fields.Date(string="Installment Start Date", tracking=True)
    is_installment_generated = fields.Boolean(string="Is Installment Generated", default=False)
    external_liability_account_id = fields.Many2one('account.account', string="Liability Account",
                                                    domain="[('company_ids', '=', chilling_center_id), ('account_type', 'in', ('liability_payable', 'liability_current', 'liability_non_current'))]")
    loan_payment_adjustment_recovery_move_ids = fields.One2many('account.move', 'loan_management_id', string="Loan Payment Adjustments")
    loan_payment_adjustment_recovery_move_count = fields.Integer(string="Loan Payment Adjustment Move Count", compute="_compute_loan_payment_adjustment_recovery_move_count", store=True)
    cash_recovery_moves_count = fields.Integer(string="Cash Recovery Move Count", compute="_compute_cash_recovery_moves_count", store=True)
    is_closed = fields.Boolean(string="Is Closed", default=False, compute="_compute_is_closed", store=True)
    loan_account_id = fields.Many2one('account.account', string="Loan Account", tracking=True, default=lambda self: self.chilling_center_id.loan_account_id.id)
    opening_balance = fields.Float(string="Already Adjusted Amount (If any)", tracking=True, default=0.0,
                                   help="Amount already adjusted for this Loan (If any)")

    total_adjusted_amount = fields.Float(string='Total Adjusted Amount', tracking=True, default=0.0, compute='_compute_total_adjusted_amount', store=True)
    total_cash_recovery_amount = fields.Float(string='Cash Recovery Amount', tracking=True, default=0.0)
    remaining_amount =  fields.Float(string='Remaining Amount', tracking=True, default=0.0, compute='_compute_remaining_amount', store=True)

    @api.depends('name', 'partner_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.name} - {rec.partner_id.name}"

    @api.depends('total_amount', 'total_adjusted_amount')
    def _compute_remaining_amount(self):
        for rec in self:
            rec.remaining_amount = (rec.total_amount or 0.0) - (rec.total_adjusted_amount or 0.0)

    @api.depends('loan_installment_line_ids.adjusted_amount', 'loan_installment_line_ids.status')
    def _compute_total_adjusted_amount(self):
        for rec in self:
            total = 0.0
            adjusted_installments = rec.loan_installment_line_ids.filtered(lambda l: l.status == 'adjusted')
            if adjusted_installments:
                total += sum(adjusted_installments.mapped('adjusted_amount'))
            rec.total_adjusted_amount = total

    @api.constrains('installment_start_date')
    def check_installment_start_date(self):
        for rec in self:
            if rec.installment_start_date and rec.installment_start_date < rec.loan_date:
                raise ValidationError("Installment start date cannot be less than loan request date!")

    @api.constrains('disburse_date')
    def check_disburse_date(self):
        for rec in self:
            if rec.disburse_date and rec.disburse_date < rec.loan_date:
                raise ValidationError("Disburse date cannot be less than loan request date!")

    @api.constrains('opening_balance')
    def check_opening_balance(self):
        for rec in self:
            if rec.opening_balance > rec.principle_amount:
                raise ValidationError("Opening balance cannot be greater than principle amount!")

    @api.onchange('chilling_center_id')
    def onchange_chilling_center_id(self):
        for rec in self:
            if rec.chilling_center_id and rec.chilling_center_id.loan_account_id:
                rec.loan_account_id = rec.chilling_center_id.loan_account_id
            else:
                rec.loan_account_id = False

    @api.depends('loan_period', 'total_amount')
    def _compute_installment_amount(self):
        for rec in self:
            if rec.loan_period > 0 and rec.total_amount > 0:
                total_weeks = int(rec.loan_period) * 4
                rec.installment_amount = round(rec.total_amount / total_weeks, 2)
            else:
                rec.installment_amount = 0.0

    @api.depends('loan_installment_line_ids.status')
    def _compute_is_closed(self):
        for rec in self:
            rec.is_closed = all([line.status == 'adjusted' for line in rec.loan_installment_line_ids]) if rec.loan_installment_line_ids else False

    @api.depends('loan_payment_adjustment_recovery_move_ids.is_cash_recovery')
    def _compute_loan_payment_adjustment_recovery_move_count(self):
        for rec in self:
            rec.loan_payment_adjustment_recovery_move_count = len(
                rec.loan_payment_adjustment_recovery_move_ids.filtered(lambda m: not m.is_cash_recovery)) if rec.loan_payment_adjustment_recovery_move_ids else 0

    @api.depends('loan_payment_adjustment_recovery_move_ids.is_cash_recovery')
    def _compute_cash_recovery_moves_count(self):
        for rec in self:
            rec.cash_recovery_moves_count = len(
                rec.loan_payment_adjustment_recovery_move_ids.filtered(lambda m: m.is_cash_recovery)) if rec.loan_payment_adjustment_recovery_move_ids else 0

    def action_view_account_moves(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Journal Entries',
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'domain': [('loan_management_id', '=', self.id)],
            'context': {'create': False, 'delete': False, 'edit': False},
        }

    def action_view_cash_recovery_moves(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Journal Entries',
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'domain': [('loan_management_id', '=', self.id), ('is_cash_recovery', '=', True)],
            'context': {'create': False, 'delete': False, 'edit': False},
        }

    @api.depends('interest_rate', 'principle_amount', 'opening_balance')
    def _compute_total_amount(self):
        for rec in self:
            principle = rec.principle_amount or 0.0
            rate = rec.interest_rate or 0.0
            opening_balance = rec.opening_balance or 0.0

            if rate > 0:
                interest = principle * (rate / 100)
                rec.total_interest = interest
                rec.total_amount = principle + interest - opening_balance
            else:
                rec.total_interest = 0.0
                rec.total_amount = principle - opening_balance

    # def button_compute_installment(self):
    #     self.ensure_one()
    #
    #     if self.loan_period <= 0:
    #         raise UserError(_("Loan period must be greater than 0 months!"))
    #
    #     if self.total_amount <= 0:
    #         raise UserError(_("Total loan amount must be greater than 0!"))
    #
    #     if not self.installment_start_date:
    #         raise UserError(_("Installment Start Date is required!"))
    #
    #     self.loan_installment_line_ids.unlink()
    #
    #     total_weeks = int(self.loan_period) * 4
    #     base_amount = round(self.total_amount / total_weeks, 2)
    #
    #     installments = []
    #     total_created = 0.0
    #     current_date = self.installment_start_date
    #     weekday = current_date.weekday()
    #
    #     for m in range(int(self.loan_period)):
    #         year = current_date.year
    #         month = current_date.month
    #
    #         month_days = calendar.monthrange(year, month)[1]
    #         dates_in_month = [
    #             date(year, month, d)
    #             for d in range(1, month_days + 1)
    #             if date(year, month, d).weekday() == weekday
    #         ]
    #
    #         selected_dates = dates_in_month[:4]
    #
    #         for i, inst_date in enumerate(selected_dates):
    #             if len(installments) == total_weeks - 1:
    #                 amount = round(self.total_amount - total_created, 2)
    #             else:
    #                 amount = base_amount
    #                 total_created += amount
    #
    #             installments.append({
    #                 'loan_management_id': self.id,
    #                 'date': inst_date,
    #                 'amount': amount,
    #                 'adjust_with_bill': True,
    #                 'status': 'not_adjusted',
    #             })
    #
    #         current_date = (date(year, month, 1) + relativedelta(months=+1))
    #
    #     self.env['loan.installment'].sudo().create(installments)
    #
    #     self.is_installment_generated = True

    def button_compute_installment(self):
        self.ensure_one()

        if self.loan_period <= 0:
            raise UserError(_("Loan period must be greater than 0 months!"))
        if self.total_amount <= 0:
            raise UserError(_("Total loan amount must be greater than 0!"))
        if not self.installment_start_date:
            raise UserError(_("Installment Start Date is required!"))

        total_months = int(self.loan_period)
        total_expected_installments = total_months * 4

        if not self.installment_amount or self.installment_amount <= 0:
            self.installment_amount = round(self.total_amount / total_expected_installments, 2)

        self.loan_installment_line_ids.unlink()

        installments = []
        weekday = self.installment_start_date.weekday()
        current_date = self.installment_start_date
        carry_shift_weeks = 0

        for month_index in range(total_months):
            year = current_date.year
            month = current_date.month

            month_days = calendar.monthrange(year, month)[1]
            weekday_dates = [
                date(year, month, d)
                for d in range(1, month_days + 1)
                if date(year, month, d).weekday() == weekday
            ]

            if month_index == 0:
                weekday_dates = [d for d in weekday_dates if d >= self.installment_start_date]

            if carry_shift_weeks:
                weekday_dates = [d + timedelta(weeks=carry_shift_weeks) for d in weekday_dates]

            has_fifth = len(weekday_dates) > 4

            first_four = weekday_dates[:4]

            if carry_shift_weeks:
                carry_shift_weeks = 0

            for inst_date in first_four:
                installments.append({
                    'loan_management_id': self.id,
                    'date': inst_date,
                    'amount': self.installment_amount,
                    'adjusted_amount': 0.0,
                    'remaining_amount': self.installment_amount,
                    'adjust_with_bill': True,
                    'status': 'not_adjusted',
                })

            if has_fifth:
                next_month = date(year, month, 1) + relativedelta(months=+1)
                next_month_days = calendar.monthrange(next_month.year, next_month.month)[1]
                next_month_weekdays = [
                    date(next_month.year, next_month.month, d)
                    for d in range(1, next_month_days + 1)
                    if date(next_month.year, next_month.month, d).weekday() == weekday
                ]
                if next_month_weekdays:
                    moved_date = next_month_weekdays[0]
                    installments.append({
                        'loan_management_id': self.id,
                        'date': moved_date,
                        'amount': self.installment_amount,
                        'adjusted_amount': 0.0,
                        'remaining_amount': self.installment_amount,
                        'adjust_with_bill': True,
                        'status': 'not_adjusted',
                    })
                    carry_shift_weeks = 1

            current_date = date(year, month, 1) + relativedelta(months=+1)

        if len(installments) > total_expected_installments:
            installments = installments[:total_expected_installments]

        self.env['loan.installment'].sudo().create(installments)
        self.is_installment_generated = True

        self.message_post(body=_(
            f"Loan Installments has been generated successfully. Installment Amount: {self.installment_amount}. "
            f"Generated by {self.env.user.name}!"
        ))

    @api.depends('loan_type', 'chilling_center_id')
    def _compute_approval_stage(self):
        for rec in self:
            if rec.loan_type and rec.chilling_center_id:
                first_stage = self.env['approval.line'].sudo().search(
                    [
                        ('config_id.approval_type', '=', rec.loan_type),
                        '|',
                        ('config_id.company_id', '=', rec.chilling_center_id.id),
                        ('config_id.company_id', '=', False),
                    ],
                    order="sequence asc",
                    limit=1
                )
                rec.approval_stage_id = first_stage.id if first_stage else False
            else:
                rec.approval_stage_id = False

    def button_make_payment(self):
        self.ensure_one()
        if self.loan_type == 'external':
            self.message_post(body=_(f"External Loan has been disbursed successfully by {self.env.user.name}!"))
        else:
            if self.total_amount == 0:
                raise UserError(_('Total Amount to Pay must be greater than 0!'))

            if not self.disburse_date:
                raise UserError(_('Disburse Date is required!'))

            if self.loan_type == 'internal':
                if not self.receiving_bank_journal_id or not self.loan_account_id:
                    raise UserError("Please set the Receiving Bank Journal and Loan Account!")

            move = self.env['account.move'].sudo().create({
                'journal_id': self.receiving_bank_journal_id.id,
                'date': self.disburse_date or fields.Date.context_today(self),
                'loan_management_id': self.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': self.receiving_bank_journal_id.default_account_id.id,
                        'debit': 0,
                        'partner_id': self.partner_id.id,
                        'name': f"{self.partner_id.name} - Loan - {self.name}",
                        'credit': self.total_amount,
                        'loan_management_id': self.id
                    }),
                    (0, 0, {
                        'account_id': self.partner_id.property_account_payable_id.id if self.loan_type == 'external' else self.loan_account_id.id,
                        'credit': 0,
                        'partner_id': self.partner_id.id,
                        'name': f"{self.partner_id.name} - Loan - {self.name}",
                        'debit': self.total_amount,
                        'loan_management_id': self.id
                    }),
                ],
            })

            move.action_post()
            self.payment_move_id = move.id
            self.message_post(body=_(f"Internal Loan has been disbursed successfully by {self.env.user.name}!"))

        self.state = 'disburse'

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
            if rec.principle_amount <= 0 or rec.loan_period <= 0:
                raise UserError(_("Principle Amount and Loan Period must be greater than 0!"))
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
                rec.state = 'cancel'
                rec.is_eligibility_checked = True
                rec.message_post(body=_("Eligibility check failed due to minimum cattle requirement not met!"))
                continue

            milk_lines = rec.partner_id.milk_collection_line_ids.filtered(
                lambda l: l.milk_collection_id.state == 'complete'
            )

            collection_days = len(set(milk_lines.mapped('milk_collection_id.date')))
            if collection_days < minimum_number_of_milk_collections:
                rec.eligibility_status = 'not_eligible'
                rec.state = 'cancel'
                rec.is_eligibility_checked = True
                rec.message_post(
                    body=_("Eligibility check failed due to minimum number of milk collections requirement not met!"))
                continue

            loan_date = rec.loan_date
            week_start = loan_date - timedelta(days=7)
            weekly_lines = milk_lines.filtered(
                lambda l: l.milk_collection_id.date and l.milk_collection_id.date >= week_start
            )
            weekly_amount = sum(weekly_lines.mapped('amount'))
            required_amount = rec.installment_amount * installment_multiplier

            if weekly_amount < required_amount:
                rec.eligibility_status = 'not_eligible'
                rec.state = 'cancel'
                rec.is_eligibility_checked = True
                rec.message_post(
                    body=_("Eligibility check failed due to weekly milk collection amount requirement not met!"))
                continue

            rec.eligibility_status = 'eligible'
            rec.is_eligibility_checked = True
            rec.message_post(body=_("Eligibility check passed! Farmer is eligible for loan!"))

    def _log_approval_history(self, from_stage, to_stage, note=''):
        for rec in self:
            rec.env['loan.approval.history'].sudo().create({
                'from_stage_id': from_stage.id if from_stage else False,
                'to_stage_id': to_stage.id if to_stage else False,
                'user_id': rec.env.user.id,
                'loan_management_id': rec.id,
                'company_id': rec.chilling_center_id.id,
                'note': note,
                'date': fields.Datetime.now(),
            })

    def action_approve(self):
        for rec in self:
            current_stage = rec.approval_stage_id
            next_stage = rec.env['approval.line'].sudo().search([
                ('approval_type', '=', rec.loan_type),
                '|',
                ('company_id', '=', rec.chilling_center_id.id),
                ('company_id', '=', False),
                ('sequence', '>', current_stage.sequence)
            ], order='sequence', limit=1)

            if next_stage and rec.env.user in current_stage.user_ids:
                rec._log_approval_history(current_stage, next_stage)
                rec.approval_stage_id = next_stage.id
                rec.state = 'in_progress'

            elif next_stage and rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")

            elif not next_stage and rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")

            else:
                rec._log_approval_history(current_stage, None)
                rec.sudo().write({
                    'is_approved': True,
                    'state': 'approve',
                })

    def unlink(self):
        for rec in self:
            if rec.state not in ('draft', 'cancel'):
                raise UserError(_('Loan can only be deleted in draft and cancel stage!'))

        return super().unlink()

    def button_open_bulk_cash_recovery(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Bulk Cash Recovery'),
            'res_model': 'loan.bulk.cash.recovery.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_loan_id': self.id,
                'default_chilling_center_id': self.chilling_center_id.id,
                'default_date': fields.Date.context_today(self),
                'default_partner_id': self.partner_id.id,
                'default_journal_id': self.receiving_bank_journal_id.id,
                'default_account_id': self.external_liability_account_id.id if self.loan_type == 'external' else self.loan_account_id.id
            }
        }


class LoanInstallment(models.Model):
    _name = 'loan.installment'
    _description = 'Loan Installment'

    name = fields.Char(string='Name', readonly=True, default='New', copy=False)
    loan_management_id = fields.Many2one('loan.management', string='Loan Management', required=True)
    partner_id = fields.Many2one('res.partner', string='Farmer', related='loan_management_id.partner_id', store=True)
    date = fields.Date(string='Date', required=True)
    amount = fields.Float(string='Amount', required=True)
    adjusted_amount = fields.Float(string='Adjusted Amount', default=0.0)
    remaining_amount = fields.Float(string='Remaining Amount', compute='_compute_remaining_amount', store=True, default=0.0)
    adjust_with_bill = fields.Boolean(string='Adjust with Bill', default=True)
    status = fields.Selection([('adjusted', 'Adjusted'), ('partially_adjusted', 'Partially Adjusted'), ('not_adjusted', 'Not Adjusted')], string='Status',
                              default='not_adjusted', compute='_compute_status', store=True)
    chilling_center_id = fields.Many2one('res.company', string='Chilling Center',
                                         related='loan_management_id.chilling_center_id', store=True)
    cash_recovery_ho_move_id = fields.Many2one('account.move', string="Cash Recovery Journal Entry (HO)")
    cash_recovery_cc_move_id = fields.Many2one('account.move', string="Cash Recovery Journal Entry (CC)")
    ho_adjustment_move_id = fields.Many2one('account.move', string="HO Adjustment Journal Entry")
    cc_adjustment_move_id = fields.Many2one('account.move', string="CC Adjustment Journal Entry")

    @api.depends('amount', 'adjusted_amount')
    def _compute_remaining_amount(self):
        for rec in self:
            rec.remaining_amount = rec.amount - rec.adjusted_amount

    @api.depends('adjusted_amount', 'amount')
    def _compute_status(self):
        for rec in self:
            if rec.adjusted_amount == 0.0:
                rec.status = 'not_adjusted'
            elif rec.adjusted_amount < rec.amount:
                rec.status = 'partially_adjusted'
            else:
                rec.status = 'adjusted'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                company = self.env['res.company'].sudo().browse(vals['chilling_center_id']) if vals.get(
                    'chilling_center_id') else self.env.company

                loan = self.env['loan.management'].sudo().browse(vals['loan_management_id'])
                partner = loan.partner_id

                prefix = ''.join(word[0] for word in company.name.split() if word).upper()
                prefix += '-INT' if vals.get('loan_type') == 'internal' else '-EXT'

                seq = self.env['ir.sequence'].next_by_code('loan.installment') or '000000'

                vals['name'] = f"{prefix}-INSTALLMENT-{partner.name or ''}-{seq}"

        return super().create(vals_list)

    def button_create_cash_recovery(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Cash Recovery'),
            'res_model': 'loan.installment.cash.recovery.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_installment_id': self.id,
                'default_partner_id': self.partner_id.id,
                'default_amount': self.remaining_amount,
                'default_date': self.date or fields.Date.context_today(self),
                'default_journal_id': self.loan_management_id.receiving_bank_journal_id.id,
                'default_account_id': self.loan_management_id.external_liability_account_id.id if self.loan_management_id.loan_type == 'external' else self.loan_management_id.loan_account_id.id
            }
        }

    def auto_adjust_loan_installment(self):
        due_lines = self.sudo().search(
            [('status', '=', 'not_adjusted'), ('date', '<=', fields.Date.context_today(self))])
        head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)
        ho_current_account = head_office.current_account_id

        if not head_office or not ho_current_account:
            raise UserError(_("Head Office or Current Account not found!"))

        for due_line in due_lines:
            partner_payable = due_line.partner_id.property_account_payable_id
            cc_current_account = due_line.chilling_center_id.current_account_id
            external_liability_account = due_line.loan_management_id.external_liability_account_id

            if due_line.loan_management_id.loan_type == 'external':
                if not partner_payable or not cc_current_account:
                    raise UserError(_("Producer Payable Account or Current Account not found!"))

                cc_move = self.env['account.move'].sudo().create({
                    'date': due_line.date,
                    'journal_id': due_line.loan_management_id.receiving_bank_journal_id.id,
                    'ref': f"Installment Adjustment for CC - {due_line.loan_management_id.name} - {due_line.name}",
                    'company_id': due_line.chilling_center_id.id,
                    'loan_installment_adjustment_id': due_line.id,
                    'loan_management_id': due_line.loan_management_id.id,
                    'line_ids': [
                        (0, 0, {
                            'account_id': ho_current_account.id,
                            'company_id': due_line.chilling_center_id.id,
                            'debit': 0,
                            'credit': due_line.amount,
                            'name': f"Adjustment for Installment {due_line.name}",
                            'loan_management_id': due_line.loan_management_id.id
                        }),
                        (0, 0, {
                            'account_id': partner_payable.id,
                            'partner_id': due_line.partner_id.id,
                            'debit': due_line.amount,
                            'company_id': due_line.chilling_center_id.id,
                            'credit': 0,
                            'name': f"Adjustment for Installment {due_line.name}",
                            'loan_management_id': due_line.loan_management_id.id
                        }),
                    ]
                })
                cc_move.sudo().action_post()

                ho_move = self.env['account.move'].sudo().create({
                    'date': due_line.date,
                    'journal_id': due_line.loan_management_id.receiving_bank_journal_id.id,
                    'ref': f"Installment Adjustment for HO - {due_line.loan_management_id.name} - {due_line.name}",
                    'company_id': head_office.id,
                    'loan_installment_adjustment_id': due_line.id,
                    'loan_management_id': due_line.loan_management_id.id,
                    'line_ids': [
                        (0, 0, {
                            'account_id': external_liability_account.id,
                            'company_id': head_office.id,
                            'debit': 0,
                            'credit': due_line.amount,
                            'name': f"Adjustment for Installment {due_line.name}",
                            'loan_management_id': due_line.loan_management_id.id
                        }),
                        (0, 0, {
                            'account_id': cc_current_account.id,
                            'debit': due_line.amount,
                            'company_id': head_office.id,
                            'credit': 0,
                            'name': f"Adjustment for Installment {due_line.name}",
                            'loan_management_id': due_line.loan_management_id.id
                        }),
                    ]
                })
                ho_move.sudo().action_post()

                due_line.sudo().write({
                    'status': 'adjusted',
                    'cc_adjustment_move_id': cc_move.id,
                    'ho_adjustment_move_id': ho_move.id
                })

            else:
                milk = self.env['product.product'].sudo().search([('is_milk', '=', True)], limit=1)
                if not milk:
                    raise UserError(_("Milk Product not found!"))
                expense_account = milk.property_account_expense_id.id or milk.categ_id.property_account_expense_categ_id.id,
                if not expense_account:
                    raise UserError(_("Expense Account not found!"))

                move = self.env['account.move'].sudo().create({
                    'date': due_line.date,
                    'journal_id': due_line.loan_management_id.receiving_bank_journal_id.id,
                    'ref': f"Installment Adjustment (Internal) - {due_line.loan_management_id.name} - {due_line.name}",
                    'company_id': due_line.chilling_center_id.id,
                    'loan_installment_adjustment_id': due_line.id,
                    'loan_management_id': due_line.loan_management_id.id,
                    'line_ids': [
                        (0, 0, {
                            'account_id': expense_account,
                            'partner_id': due_line.partner_id.id,
                            'debit': due_line.amount,
                            'credit': 0,
                            'company_id': due_line.chilling_center_id.id,
                            'name': f"Adjustment for Installment {due_line.name}",
                            'loan_management_id': due_line.loan_management_id.id
                        }),
                        (0, 0, {
                            'account_id': due_line.loan_management_id.loan_account_id.id,
                            'debit': 0,
                            'partner_id': due_line.partner_id.id,
                            'credit': due_line.amount,
                            'company_id': due_line.chilling_center_id.id,
                            'name': f"Adjustment for Installment {due_line.name}",
                            'loan_management_id': due_line.loan_management_id.id
                        }),
                    ]
                })
                move.sudo().action_post()

                due_line.sudo().write({
                    'status': 'adjusted',
                    'cc_adjustment_move_id': move.id
                })

