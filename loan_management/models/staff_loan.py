from odoo import api, fields, models, _
from odoo.exceptions import UserError
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta
from calendar import monthrange


class StaffLoan(models.Model):
    _name = 'staff.loan'
    _description = 'Staff Loan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    def _get_default_ho_company(self):
        return self.env['res.company'].sudo().search([('is_head_office', '=', True)])

    name = fields.Char(string='Staff Loan Reference', required=True, readonly=True, default='New', copy=False)
    date = fields.Date(string='Loan Date', required=True, default=fields.Date.context_today, tracking=True)
    employee_id = fields.Many2one('hr.employee', string='Staff', tracking=True)
    principle_amount = fields.Float(string='Principal Amount', required=True, tracking=True)
    opening_amount = fields.Float(string='Opening Amount', tracking=True)
    chilling_center_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)
    cc_code = fields.Char(string="CC Code", related='chilling_center_id.cc_code', store=True)
    interest_rate = fields.Float(string="Interest Rate", tracking=True)
    total_interest = fields.Float(string="Total Interest", compute="_compute_total_interest", store=True)
    total_amount = fields.Float(string="Actual Principal Amount", compute="_compute_total_amount", store=True)
    loan_period = fields.Float(string="Loan Period (In Months)", tracking=True)
    state = fields.Selection(
        [('draft', 'Draft'), ('confirm', 'Confirm'), ('disburse', 'Disbursed'),
         ('cancel', 'Cancel')], default='draft', tracking=True, string="Status")
    journal_id = fields.Many2one('account.journal', string="Journal", domain="[('type', 'in', ('bank', 'cash')), '|', ('company_id', '=', False), ('company_id', '=', chilling_center_id)]", tracking=True)
    interest_account_id = fields.Many2one('account.account', string="Interest Income Account (Head Office)", tracking=True, domain="[('company_ids', 'in', ho_company_id)]")
    advance_account_id = fields.Many2one('account.account', string="Advance Staff Loan Account", tracking=True, domain="[('company_ids', 'in', chilling_center_id)]")
    notes = fields.Html(string="Description")
    installment_amount = fields.Float(string="Installment Amount", compute="_compute_installment_amount", store=True)
    is_closed = fields.Boolean(string="Is Closed", compute="_compute_is_closed", store=True)
    disbursement_date = fields.Date(string="Disbursement Date", tracking=True)
    installment_start_date = fields.Date(string="Installment Start Date", tracking=True)
    staff_installment_line_ids = fields.One2many('staff.loan.installment.line', 'staff_loan_id', string='Installment Lines')
    disbursement_move_id = fields.Many2one('account.move', string='Disbursement Journal Entry')
    already_adjusted_amount = fields.Float(string="Already Adjusted Amount", compute="_compute_already_adjusted_amount",
                                           store=True)
    remaining_amount = fields.Float(string="Remaining Amount", compute="_compute_already_adjusted_amount", store=True)
    staff_loan_move_ids = fields.One2many('account.move', 'staff_loan_id', string='Loan Journal Entries')
    staff_loan_move_count = fields.Integer(string='Journal Entry Count', compute='compute_staff_loan_move_count', store=True)
    ho_company_id = fields.Many2one('res.company', string='Head Office', default=_get_default_ho_company)
    is_installment_generated = fields.Boolean(string="Is Installment Generated", default=False)

    loan_type_id = fields.Many2one('staff.loan.type', string="Loan Type", tracking=True)
    expense_account_id = fields.Many2one('account.account', string="Expense Account", tracking=True, domain="[('company_ids', 'in', chilling_center_id)]")

    @api.depends('name', 'employee_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.name} - {rec.employee_id.name}"

    @api.constrains('installment_start_date')
    def _check_installment_start_date(self):
        for rec in self:
            if rec.installment_start_date and rec.installment_start_date < rec.date:
                raise UserError(_("Installment Start Date must be greater than or equal to Loan Date"))

    @api.constrains('disbursement_date')
    def _check_disbursement_date(self):
        for rec in self:
            if rec.disbursement_date and rec.disbursement_date < rec.date:
                raise UserError(_("Disbursement Date must be greater than or equal to Loan Date"))

    @api.depends('staff_loan_move_ids')
    def compute_staff_loan_move_count(self):
        for rec in self:
            rec.staff_loan_move_count = len(rec.staff_loan_move_ids) if rec.staff_loan_move_ids else 0

    def action_view_staff_loan_move(self):
        self.ensure_one()
        return {
            'name': _('Journal Entries'),
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'type': 'ir.actions.act_window',
            'domain': [('id', 'in', self.staff_loan_move_ids.ids)],
            'context': {'create': False, 'delete': False, 'edit': False}
        }

    @api.depends('staff_installment_line_ids.installment', 'staff_installment_line_ids.status', 'total_amount', 'total_interest')
    def _compute_already_adjusted_amount(self):
        for rec in self:
            rec.already_adjusted_amount = sum([line.installment for line in rec.staff_installment_line_ids if
                                               line.status == 'adjusted']) if rec.staff_installment_line_ids else 0
            rec.remaining_amount = rec.total_amount + rec.total_interest - rec.already_adjusted_amount if rec.total_amount else 0



    @api.depends('staff_installment_line_ids.status')
    def _compute_is_closed(self):
        for rec in self:
            rec.is_closed = all([line.status == 'adjusted' for line in
                                 rec.staff_installment_line_ids]) if rec.staff_installment_line_ids else False

    @api.depends('staff_installment_line_ids.interest')
    def _compute_total_interest(self):
        for loan in self:
            loan.total_interest = sum(
                loan.staff_installment_line_ids.mapped('interest')) if loan.staff_installment_line_ids else 0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                company = self.env['res.company'].sudo().browse(vals['chilling_center_id']) if vals.get(
                    'chilling_center_id') else self.env.company

                prefix = ''.join(word[0] for word in company.name.split() if word).upper()

                seq = self.env['ir.sequence'].next_by_code('staff.loan') or '000000'

                vals['name'] = f"{prefix}-S-L-{seq}"

        return super().create(vals_list)

    @api.depends('principle_amount', 'opening_amount')
    def _compute_total_amount(self):
        for rec in self:
            principle = rec.principle_amount or 0.0
            opening_balance = rec.opening_amount or 0.0

            rec.total_amount = principle - opening_balance

    @api.depends('total_amount', 'interest_rate', 'loan_period')
    def _compute_installment_amount(self):
        for loan in self:
            if loan.total_amount > 0 and loan.loan_period > 0 and loan.interest_rate >= 0:
                r = loan.interest_rate / 12 / 100
                n = int(loan.loan_period)
                P = loan.total_amount

                if r == 0:
                    precise_emi = P / n
                else:
                    precise_emi = P * r * (1 + r) ** n / ((1 + r) ** n - 1)

                if loan.staff_installment_line_ids:
                    loan.installment_amount = loan.staff_installment_line_ids[0].installment
                else:
                    loan.installment_amount = round(precise_emi, 2)
            else:
                loan.installment_amount = 0

    def action_confirm(self):
        for rec in self:
            if rec.state == 'draft':
                if rec.principle_amount <= 0 or rec.loan_period <= 0 or rec.interest_rate <= 0:
                    raise UserError(_('Please set Principle Amount, Loan Period and Interest Rate!'))

                rec.state = 'confirm'

    def action_disburse(self):
        self.ensure_one()
        if self.total_amount == 0:
            raise UserError(_('Total Amount to Pay must be greater than 0!'))

        if not self.journal_id or not self.advance_account_id or not self.expense_account_id:
            raise UserError(_('Please select a Journal, Advance Account and Expense Account!'))

        if not self.disbursement_date:
            raise UserError(_('Please select the Disbursement Date!'))

        move = self.env['account.move'].sudo().create({
            'journal_id': self.journal_id.id,
            'date': self.disbursement_date or fields.Date.context_today(self),
            'ref': f"Disbursement for {self.employee_id.name} - {self.name}",
            'staff_loan_id': self.id,
            'line_ids': [
                (0, 0, {
                    'account_id': self.journal_id.default_account_id.id,
                    'debit': 0,
                    'name': 'Loan Disbursed',
                    'credit': self.total_amount,
                    'staff_loan_id': self.id
                }),
                (0, 0, {
                    'account_id': self.advance_account_id.id,
                    'credit': 0,
                    'name': 'Loan Paid',
                    'debit': self.total_amount,
                    'staff_loan_id': self.id
                }),
            ],
        })

        move.action_post()
        self.disbursement_move_id = move.id
        self.state = 'disburse'
        self.message_post(body=_(f"Loan has been disbursed successfully by {self.env.user.name}!"))

    def action_cancel(self):
        for rec in self:
            if rec.state in ('draft', 'confirm'):
                rec.state = 'cancel'

    def button_generate_installment_schedule(self):
        self.ensure_one()

        if any(line.status == 'adjusted' for line in self.staff_installment_line_ids):
            raise UserError(
                _("You cannot generate an installment schedule for a loan that has already been adjusted!")
            )

        if not self.total_amount or self.total_amount <= 0:
            raise UserError(_("Total Amount must be provided and greater than 0!"))

        if not self.loan_period or self.loan_period <= 0:
            raise UserError(_("Loan Period must be provided and greater than 0!"))

        if self.interest_rate is None or self.interest_rate < 0:
            raise UserError(_("Interest Rate must be provided and ≥ 0!"))

        if not self.installment_start_date:
            raise UserError(_("Installment Start Date must be provided!"))

        if any(line.status == 'adjusted' for line in self.staff_installment_line_ids):
            raise UserError(
                _("You cannot generate an installment schedule for a loan that has already been adjusted!")
            )

        self.staff_installment_line_ids.unlink()

        P = self.total_amount
        r = self.interest_rate / 12 / 100
        n = int(self.loan_period)

        if r == 0:
            precise_emi = P / n
        else:
            precise_emi = P * r * (1 + r) ** n / ((1 + r) ** n - 1)

        opening_principal = P
        current_date = self.installment_start_date
        lines = []

        for i in range(n):
            due_date = current_date + relativedelta(months=1)
            interest = round(opening_principal * r, 2)

            if i == n - 1:
                principal_part = opening_principal
                installment = round(principal_part + interest, 2)
                closing_principal = 0.0
            else:
                principal_part = round(precise_emi - interest, 2)
                if principal_part > opening_principal:
                    principal_part = opening_principal
                    installment = round(principal_part + interest, 2)
                else:
                    installment = round(precise_emi, 2)
                closing_principal = round(opening_principal - principal_part, 2)

            lines.append((0, 0, {
                'staff_loan_id': self.id,
                'opening_principal': opening_principal,
                'installment': installment,
                'interest': interest,
                'due_date': due_date,
                'closing_principal': closing_principal,
            }))

            opening_principal = closing_principal
            current_date = due_date

        self.staff_installment_line_ids = lines
        self.is_installment_generated = True

    def unlink(self):
        for rec in self:
            if rec.state not in ('draft', 'cancel'):
                raise UserError(_('Loan can only be deleted in draft and cancel stage!'))
        return super(StaffLoan, self).unlink()


class StaffLoanInstallmentLine(models.Model):
    _name = 'staff.loan.installment.line'
    _description = 'Staff Loan Installment Line'


    name = fields.Char(string="Staff Loan Installment Reference", readonly=True, default='New', copy=False)
    staff_loan_id = fields.Many2one('staff.loan', string="Loan", ondelete='cascade', index=True)
    employee_id = fields.Many2one('hr.employee', string="Employee", related='staff_loan_id.employee_id', store=True)
    opening_principal = fields.Float(string="Opening Principal")
    installment = fields.Float(string="Installment")
    interest = fields.Float(string="Interest")
    closing_principal = fields.Float(string="Closing Principal")
    due_date = fields.Date(string="Due Date")
    status = fields.Selection([('adjusted', 'Adjusted'), ('not_adjusted', 'Not Adjusted')], default='not_adjusted',
                                      string="Status")
    is_hold = fields.Boolean(string="Hold?", default=False)
    repayment_date = fields.Date(string="Repayment Date")
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center",
                                         related='staff_loan_id.chilling_center_id', store=True)
    staff_loan_installment_ho_move_id = fields.Many2one('account.move', string="Head Office Journal Entry")
    staff_loan_installment_cc_move_id = fields.Many2one('account.move', string="Chilling Center Journal Entry")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                company = self.env['res.company'].sudo().browse(vals['chilling_center_id']) if vals.get(
                    'chilling_center_id') else self.env.company

                loan = self.env['staff.loan'].sudo().browse(vals['staff_loan_id'])
                partner = loan.employee_id

                prefix = ''.join(word[0] for word in company.name.split() if word).upper()

                seq = self.env['ir.sequence'].next_by_code('staff.loan') or '000000'

                vals['name'] = f"{prefix}-S-L-INS-{partner.name or ''}-{seq}"

        return super().create(vals_list)

    def auto_adjust_staff_loan_installment(self):
        today = fields.Date.context_today(self)

        domain = [
            '|',
            '&', '&',
            ('status', '=', 'not_adjusted'),
            ('is_hold', '=', False),
            ('due_date', '<=', today),
            '&', '&',
            ('status', '=', 'not_adjusted'),
            ('is_hold', '=', True),
            ('repayment_date', '<=', today),
        ]

        due_lines = self.sudo().search(domain)

        head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)
        ho_current_account = head_office.current_account_id
        ho_interest_journal = head_office.interest_journal_id

        if not head_office or not ho_current_account or not ho_interest_journal:
            raise UserError(_("Head Office or Current Account or Interest Journal not found!"))

        for due_line in due_lines:
            cc_current_account = due_line.chilling_center_id.current_account_id

            if not cc_current_account:
                raise UserError(_("Chilling Center Current Account not found!"))

            if not due_line.staff_loan_id.interest_account_id:
                raise UserError(_("Interest Account not found!"))

            cc_move = self.env['account.move'].sudo().create({
                'date': due_line.due_date,
                'journal_id': due_line.staff_loan_id.journal_id.id,
                'ref': f"Installment Adjustment for CC - {due_line.name}",
                'company_id': due_line.chilling_center_id.id,
                'staff_loan_installment_id': due_line.id,
                'staff_loan_id': due_line.staff_loan_id.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': due_line.staff_loan_id.advance_account_id.id,
                        'company_id': due_line.chilling_center_id.id,
                        'debit': 0,
                        'credit': due_line.installment,
                        'staff_loan_id': due_line.staff_loan_id.id,
                        'staff_loan_installment_id': due_line.id,
                    }),
                    (0, 0, {
                        'account_id': ho_current_account.id,
                        'company_id': due_line.chilling_center_id.id,
                        'debit': 0,
                        'credit': due_line.interest,
                        'staff_loan_id': due_line.staff_loan_id.id,
                        'staff_loan_installment_id': due_line.id,
                    }),
                    (0, 0, {
                        'account_id': due_line.staff_loan_id.expense_account_id.id,
                        'company_id': due_line.chilling_center_id.id,
                        'debit': (due_line.installment + due_line.interest),
                        'credit': 0,
                        'staff_loan_id': due_line.staff_loan_id.id,
                        'staff_loan_installment_id': due_line.id,
                    }),
                ],
            })
            cc_move.action_post()

            ho_move = self.env['account.move'].sudo().create({
                'date': due_line.due_date,
                'journal_id': ho_interest_journal.id,
                'ref': f"Installment Adjustment for HO - {due_line.name}",
                'company_id': head_office.id,
                'staff_loan_installment_id': due_line.id,
                'staff_loan_id': due_line.staff_loan_id.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': cc_current_account.id,
                        'company_id': head_office.id,
                        'debit': due_line.interest,
                        'credit': 0,
                        'staff_loan_id': due_line.staff_loan_id.id,
                        'staff_loan_installment_id': due_line.id,
                    }),
                    (0, 0, {
                        'account_id': due_line.staff_loan_id.interest_account_id.id,
                        'company_id': head_office.id,
                        'debit': 0,
                        'credit': due_line.interest,
                        'staff_loan_id': due_line.staff_loan_id.id,
                        'staff_loan_installment_id': due_line.id,
                    })
                ],
            })
            ho_move.action_post()

            due_line.sudo().write({'status': 'adjusted',
                                   'staff_loan_installment_ho_move_id': ho_move.id,
                                   'staff_loan_installment_cc_move_id': cc_move.id})


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    staff_loan_installment_ids = fields.One2many('staff.loan.installment.line', 'employee_id', string='Installments')
    staff_loan_ids = fields.One2many('staff.loan', 'employee_id', string='Loans')
    staff_loan_count = fields.Integer(compute='_compute_staff_loan_count', string='Number of Loans', store=True)
    installment_count = fields.Integer(compute='_compute_installment_count', string='Number of Installments', store=True)

    @api.depends('staff_loan_ids')
    def _compute_staff_loan_count(self):
        for employee in self:
            employee.staff_loan_count = len(employee.staff_loan_ids) if employee.staff_loan_ids else 0

    @api.depends('staff_loan_installment_ids')
    def _compute_installment_count(self):
        for employee in self:
            employee.installment_count = len(employee.staff_loan_installment_ids) if employee.staff_loan_installment_ids else 0

    def action_view_staff_loan(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Staff Loans',
            'view_mode': 'list,form',
            'res_model': 'staff.loan',
            'domain': [('employee_id', '=', self.id)],
            'context': {'create': False, 'delete': False, 'edit': False},
        }

    def action_view_staff_loan_installment(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Staff Loan Installments',
            'view_mode': 'list',
            'res_model': 'staff.loan.installment.line',
            'view_id': self.env.ref('loan_management.view_installment_list').id,
            'domain': [('employee_id', '=', self.id)],
            'context': {'create': False, 'delete': False, 'edit': False},
        }


class StaffLoanType(models.Model):
    _name = 'staff.loan.type'
    _description = 'Staff Loan Type'

    name = fields.Char(string='Type', required=True)
