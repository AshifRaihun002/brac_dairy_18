from odoo import api, fields, models, _
from odoo.exceptions import UserError
from dateutil.relativedelta import relativedelta


class LoanModification(models.Model):
    _name = 'loan.modification'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Loan Modification'

    name = fields.Char(string='Loan Modification Reference', required=True, readonly=True, default='New', copy=False)
    staff_loan_id = fields.Many2one('staff.loan', string='Loan', ondelete='cascade', index=True)
    date = fields.Date(string='Modification Date', default=fields.Date.context_today)
    type = fields.Selection([('hold', 'Loan Hold'), ('transfer', 'Loan Transfer')],
                            string="Type", tracking=True)
    installment_id = fields.Many2one('staff.loan.installment.line', string="Installment", tracking=True)
    installment_due_date = fields.Date(string="Installment Due Date", related='installment_id.due_date', store=True)
    repayment_date = fields.Date(string="Repayment Date", tracking=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    employee_id = fields.Many2one('hr.employee', string='Staff', tracking=True)
    notes = fields.Html(string="Description")
    recompute_installments = fields.Boolean(string="Recompute Other Installments?", default=False)
    hold_all_installments = fields.Boolean(string="Hold All Installments?", default=False)
    state = fields.Selection([('draft', 'Draft'), ('confirm', 'Confirm'), ('hold', 'Hold'), ('transfer', 'Transfer'),
                              ('received', 'Received'), ('cancel', 'Cancel')], default='draft', tracking=True)
    to_company_id = fields.Many2one('res.company', string='To Company', tracking=True)
    already_adjusted_amount = fields.Float(string="Already Adjusted Amount", compute="_compute_already_adjusted_amount", store=True)
    remaining_amount = fields.Float(string="Remaining Amount", compute="_compute_already_adjusted_amount", store=True)
    account_move_ids = fields.One2many('account.move', 'loan_modification_id', string='Journal Entries')
    account_move_count = fields.Integer(compute='compute_account_move_count', string='Number of Journal Entries', store=True)

    @api.depends('account_move_ids')
    def compute_account_move_count(self):
        for rec in self:
            rec.account_move_count = len(rec.account_move_ids) if rec.account_move_ids else 0

    def action_view_account_move(self):
        self.ensure_one()
        return {
            'name': _('Journal Entries'),
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'type': 'ir.actions.act_window',
            'domain': [('id', 'in', self.account_move_ids.ids)],
            'context': {'create': False, 'delete': False, 'edit': False},
        }

    @api.depends('staff_loan_id.already_adjusted_amount', 'staff_loan_id.remaining_amount')
    def _compute_already_adjusted_amount(self):
        for rec in self:
            rec.already_adjusted_amount = rec.staff_loan_id.already_adjusted_amount or 0
            rec.remaining_amount = rec.staff_loan_id.remaining_amount or 0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                company = self.env['res.company'].sudo().browse(vals['company_id']) if vals.get(
                    'company_id') else self.env.company

                prefix = ''.join(word[0] for word in company.name.split() if word).upper()

                seq = self.env['ir.sequence'].next_by_code('staff.loan.modification') or '000000'

                vals['name'] = f"{prefix}-STAFF-LOAN-MOD-{seq}"

        return super().create(vals_list)

    def button_confirm(self):
        for rec in self:
            if rec.state == 'draft':
                rec.state = 'confirm'

    def button_cancel(self):
        for rec in self:
            rec.state = 'cancel'

    def button_hold(self):
        self.ensure_one()

        if not self.installment_id:
            raise UserError(_("Please select an Installment to modify!"))

        self.installment_id.sudo().write({
            'is_hold': True,
            'repayment_date': self.repayment_date or False,
        })

        if self.recompute_installments:
            if not self.repayment_date:
                raise UserError(_("Please set a Repayment Date to recompute installments!"))

            other_installments = self.staff_loan_id.staff_installment_line_ids.filtered(
                lambda l: l.due_date > self.installment_id.due_date and l.status == 'not_adjusted'
            ).sorted(key=lambda l: l.due_date)

            new_due_date = self.repayment_date
            for inst in other_installments:
                new_due_date = new_due_date + relativedelta(months=1)
                inst.sudo().write({'due_date': new_due_date})

        if self.hold_all_installments:
            other_installments = self.staff_loan_id.staff_installment_line_ids.filtered(
                lambda l: l.due_date > self.installment_id.due_date and l.status == 'not_adjusted'
            )

            for inst in other_installments:
                inst.sudo().write({'is_hold': True})

        self.state = 'hold'
        self.message_post(body=_(
            "Loan modification applied: Installment %s set on hold!"
        ) % self.installment_id.name)

    def unlink(self):
        for rec in self:
            if rec.state not in ('draft', 'confirm', 'cancel'):
                raise UserError(_('Loan Modification can only be deleted in draft, confirm and cancel stage!'))

    def button_transfer(self):
        self.ensure_one()

        if not self.to_company_id:
            raise UserError(_("Please select the Company to transfer the loan!"))

        if not self.staff_loan_id:
            raise UserError(_("No Loan found for this modification!"))

        if self.staff_loan_id.state != 'disburse':
            raise UserError(_("Loan is not in disburse stage!"))

        not_adjusted_installments = self.staff_loan_id.staff_installment_line_ids.filtered(
            lambda l: l.status != 'adjusted'
        )

        if not not_adjusted_installments:
            raise UserError(_("All installments are already adjusted, nothing to transfer!"))

        for inst in not_adjusted_installments:
            inst.sudo().write({'chilling_center_id': self.to_company_id.id})

        self.staff_loan_id.sudo().write({'chilling_center_id': self.to_company_id.id})
        self.action_post_journal_entries()

        self.state = 'transfer'
        self.message_post(body=_(
            "Loan %s transferred to %s. %s installments updated."
        ) % (self.staff_loan_id.name, self.to_company_id.name, len(not_adjusted_installments)))

    def action_post_journal_entries(self):
        self.ensure_one()
        head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)
        if not head_office:
            raise UserError(_("Head Office not found!"))
        ho_current_account = head_office.current_account_id
        if not ho_current_account:
            raise UserError(_("Head Office Current Account not found!"))

        cc1_current_account = self.company_id.current_account_id
        cc2_current_account = self.to_company_id.current_account_id

        cc2_loan_journal = self.to_company_id.loan_journal_id
        ho_loan_journal = head_office.loan_journal_id

        if not cc1_current_account or not cc2_current_account:
            raise UserError(_("Current Accounts not found!"))

        if not cc2_loan_journal or not ho_loan_journal:
            raise UserError(_("Loan Journals not found for Head Office or Chilling Center!"))


        cc1_move = self.env['account.move'].sudo().create({
            'date': self.date,
            'journal_id': self.staff_loan_id.journal_id.id,
            'ref': f"Loan Modification for {self.staff_loan_id.name} - {self.name}",
            'company_id': self.company_id.id,
            'loan_modification_id': self.id,
            'staff_loan_id': self.staff_loan_id.id,
            'line_ids': [
                (0, 0, {
                    'account_id': self.staff_loan_id.advance_account_id.id,
                    'company_id': self.company_id.id,
                    'debit': 0,
                    'credit': self.remaining_amount,
                    'staff_loan_id': self.staff_loan_id.id,
                    'loan_modification_id': self.id,
                }),
                (0, 0, {
                    'account_id': ho_current_account.id,
                    'company_id': self.company_id.id,
                    'debit': self.remaining_amount,
                    'credit': 0,
                    'staff_loan_id': self.staff_loan_id.id,
                    'loan_modification_id': self.id,
                }),
            ],
        })
        cc1_move.sudo().action_post()


    def button_receive(self):
        self.ensure_one()
        head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)
        if not head_office:
            raise UserError(_("Head Office not found!"))
        ho_current_account = head_office.current_account_id
        if not ho_current_account:
            raise UserError(_("Head Office Current Account not found!"))

        cc1_current_account = self.company_id.current_account_id
        cc2_current_account = self.to_company_id.current_account_id

        cc2_loan_journal = self.to_company_id.loan_journal_id
        ho_loan_journal = head_office.loan_journal_id

        if not cc1_current_account or not cc2_current_account:
            raise UserError(_("Current Accounts not found!"))

        if not cc2_loan_journal or not ho_loan_journal:
            raise UserError(_("Loan Journals not found for Head Office or Chilling Center!"))

        cc2_move = self.env['account.move'].sudo().create({
            'date': self.date,
            'journal_id': cc2_loan_journal.id,
            'ref': f"Loan Modification for {self.staff_loan_id.name} - {self.name}",
            'company_id': self.to_company_id.id,
            'loan_modification_id': self.id,
            'staff_loan_id': self.staff_loan_id.id,
            'line_ids': [
                (0, 0, {
                    'account_id': ho_current_account.id,
                    'company_id': self.to_company_id.id,
                    'debit': 0,
                    'credit': self.remaining_amount,
                    'staff_loan_id': self.staff_loan_id.id,
                    'loan_modification_id': self.id,
                }),
                (0, 0, {
                    'account_id': self.staff_loan_id.advance_account_id.id,
                    'company_id': self.to_company_id.id,
                    'debit': self.remaining_amount,
                    'credit': 0,
                    'staff_loan_id': self.staff_loan_id.id,
                    'loan_modification_id': self.id,
                }),
            ],
        })
        cc2_move.sudo().action_post()

        ho_move = self.env['account.move'].sudo().create({
            'date': self.date,
            'journal_id': ho_loan_journal.id,
            'ref': f"Loan Modification for {self.staff_loan_id.name} - {self.name}",
            'company_id': head_office.id,
            'loan_modification_id': self.id,
            'staff_loan_id': self.staff_loan_id.id,
            'line_ids': [
                (0, 0, {
                    'account_id': cc1_current_account.id,
                    'company_id': head_office.id,
                    'debit': 0,
                    'credit': self.remaining_amount,
                    'staff_loan_id': self.staff_loan_id.id,
                    'loan_modification_id': self.id,
                }),
                (0, 0, {
                    'account_id': cc2_current_account.id,
                    'company_id': head_office.id,
                    'debit': self.remaining_amount,
                    'credit': 0,
                    'staff_loan_id': self.staff_loan_id.id,
                    'loan_modification_id': self.id,
                }),
            ],
        })
        ho_move.sudo().action_post()
        self.state = 'received'
        self.message_post(body=_("Loan %s received at %s." % (self.name, self.to_company_id.name)))

