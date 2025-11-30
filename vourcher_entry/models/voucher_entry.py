from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
from datetime import datetime
from contextlib import ExitStack, contextmanager
from odoo.tools import float_round


class VoucherEntry(models.Model):
    _name = 'voucher.entry'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'analytic.mixin']
    _description = 'Vouchers'
    _order = 'id desc'

    VOUCHER_TYPES = [
        ('debit_voucher', 'Debit Voucher'),
        ('credit_voucher', 'Credit Voucher'),
        ('transfer_voucher', 'Transfer Voucher'),
        ('journal_voucher', 'Journal Voucher')
    ]

    voucher_type = fields.Selection(VOUCHER_TYPES, string="Voucher Type", required=True)
    name = fields.Char(string='Reference', required=True, copy=False, readonly=True, default='New')
    date = fields.Date(string="Date", default=fields.Date.context_today, tracking=True)
    amount = fields.Float(string="Amount", tracking=True, compute='_compute_total_amount',
                          store=True, )
    description = fields.Text(string="Description")
    account_id = fields.One2many(comodel_name='credit.line.entry', inverse_name='voucher_id',
                                 string="Credit Line Entry", copy=True,
                                 auto_join=True)
    journal_id = fields.Many2one('account.journal', string="Credit Journal", tracking=True)
    voucher_number = fields.Many2one('account.move', string="Journal Entry", readonly=True)
    payment_journal_id = fields.Many2one('account.journal', string='Credit Payment Journal', required=False, store=True,
                                         tracking=True)

    deb_account_id = fields.One2many(comodel_name='debit.line.entry', inverse_name='voucher_id',
                                     string="Debit Line Entry", copy=True,
                                     auto_join=True)
    deb_journal_id = fields.Many2one('account.journal', string="Debit Journal")
    deb_payment_journal_id = fields.Many2one('account.journal', string='Debit Payment Journal', required=False,
                                             store=True)
    to_journal_id = fields.Many2one('account.journal', string="TO Journal")
    from_journal_id = fields.Many2one('account.journal', string="From Journal")

    bank_name = fields.Char(string="Bank Name", tracking=True)
    cheque_number = fields.Text(string="Cheque Number", tracking=True)

    company_id = fields.Many2one(
        'res.company', string="Company", required=True, default=lambda self: self.env.company, readonly=True
    )

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
        ('posted', 'Posted')
    ], default='draft', string="Status", tracking=True)

    jv_journal_id = fields.Many2one('account.journal', string="Journal")

    jv_line_ids = fields.One2many(
        comodel_name='journal.voucher.entry',
        inverse_name='voucher_id',
        string="Voucher Entry Line",
        copy=True,
        auto_join=True,

    )

    stage_id = fields.Many2one(
        "approval.line",
        "Approval Stage",
        copy=False,
        tracking=True,
        default=lambda self: self.env["approval.line"].sudo().search(
            [('config_id.approval_type', '=', 'voucher')],
            order="sequence asc",
            limit=1,
        ),
    )

    voucher_approval_history_ids = fields.One2many(
        comodel_name='voucher.approval.history',
        inverse_name='voucher_id',
        string="Approval History")


    @api.onchange('from_journal_id', 'voucher_type', 'to_journal_id')
    def _onchange_from_journal_id(self):
        for rec in self:
            if rec.voucher_type == 'transfer_voucher' and rec.from_journal_id.type == 'bank':
                rec.bank_name = rec.from_journal_id.bank_id.name
            if rec.voucher_type == 'transfer_voucher' and rec.to_journal_id.type == 'bank':
                rec.bank_name = rec.to_journal_id.bank_id.name

    @api.constrains('cheque_number')
    def _check_cheque_number(self):
        for record in self:
            if record.cheque_number and not record.cheque_number.isdigit():
                raise ValidationError("Cheque Number must contain only numeric characters.")


    @api.constrains('voucher_type', 'amount')
    def check_amount(self):
        for rec in self:
            if rec.voucher_type == 'transfer_voucher' and rec.amount <= 0:
                raise ValidationError(_('Amount must be greater than zero.'))

    @api.model
    def create(self, vals):
        """Override the create method to assign a sequence number dynamically based on voucher type."""
        if vals.get('name', 'New') == 'New':
            # Check if voucher_type exists in vals
            voucher_type = vals.get('voucher_type')

            if voucher_type:
                # Generate the sequence number based on the voucher type
                sequence_code = {
                    'debit_voucher': 'debit.voucher',
                    'credit_voucher': 'credit.voucher',
                    'transfer_voucher': 'transfer.voucher',
                    'journal_voucher': 'journal.voucher'
                }.get(voucher_type, 'journal.voucher')
                new_seq = self.env['ir.sequence'].next_by_code(sequence_code) or '/'
                vals['name'] = new_seq

        return super(VoucherEntry, self).create(vals)

    show_debit_fields = fields.Boolean(compute='_compute_show_fields', store=False)
    show_credit_fields = fields.Boolean(compute='_compute_show_fields', store=False)

    @api.depends('voucher_type')
    def _compute_show_fields(self):
        """Dynamically show/hide fields based on voucher type."""
        for record in self:
            if record.voucher_type == 'debit_voucher':
                record.show_debit_fields = True
                record.show_credit_fields = False
            elif record.voucher_type == 'credit_voucher':
                record.show_debit_fields = False
                record.show_credit_fields = True
            else:  # Transfer voucher
                record.show_debit_fields = False
                record.show_credit_fields = False

    @api.onchange('voucher_type')
    def _onchange_voucher_type(self):
        """Make fields mandatory or optional based on the voucher type."""
        if self.voucher_type == 'debit_voucher':
            self.deb_account_id = False
            self.deb_journal_id = False
            self.deb_payment_journal_id = False
        elif self.voucher_type == 'credit_voucher':
            self.account_id = False
            self.journal_id = False
            self.payment_journal_id = False


    def action_create_journal_entry(self):
        for voucher in self:
            if voucher.voucher_number:
                existing_move = self.env['account.move'].browse(voucher.voucher_number.id)
                if existing_move and existing_move.state == 'draft':
                    move_vals = {'line_ids': []}
                else:
                    move_vals = {
                        'ref': voucher.name,
                        'date': voucher.date,
                        'journal_id': None,
                        'line_ids': []
                    }

            journal_id = None

            if voucher.voucher_type == 'debit_voucher':
                if not voucher.deb_account_id or not voucher.deb_journal_id or not voucher.deb_payment_journal_id:
                    raise UserError(_(
                        'Please ensure that Debit Account, Debit Journal, and Debit Payment Journal are set for Debit Vouchers.'))
                journal_id = voucher.deb_journal_id.id
            elif voucher.voucher_type == 'credit_voucher':
                if not voucher.account_id or not voucher.journal_id or not voucher.payment_journal_id:
                    raise UserError(_(
                        'Please ensure that Credit Account, Credit Journal, and Credit Payment Journal are set for Credit Vouchers.'))
                journal_id = voucher.journal_id.id
            elif voucher.voucher_type == 'transfer_voucher':
                if not voucher.to_journal_id or not voucher.from_journal_id:
                    raise UserError(
                        _('Please ensure both the debit and credit accounts are set for Transfer Vouchers.'))
                journal_id = voucher.from_journal_id.id



            elif voucher.voucher_type == 'journal_voucher':

                if not voucher.jv_journal_id or not voucher.jv_line_ids:
                    raise UserError(_('Please ensure that the Journal and Journal Lines are set for Journal Vouchers.'))

                # Loop through each line in jv_line_ids

                for line in voucher.jv_line_ids:

                    if not line.account_id:  # Ensure each line has an account

                        raise UserError(_('Please ensure that each line has an account set.'))

                    # Ensure that the line has debit and credit amounts set (if applicable)

                journal_id = voucher.jv_journal_id.id

            # Validate that journal_id is set
            if not journal_id:
                raise UserError(_('The journal must be set before creating a journal entry.'))

            # Prepare common journal entry values
            move_vals = {
                'ref': voucher.name,
                'date': voucher.date,
                'journal_id': journal_id,  # Use the validated journal_id
                'line_ids': []
            }

            if voucher.voucher_type == 'debit_voucher':
                # For Debit Voucher: Debit the account, Credit bank/cash account
                for line in voucher.deb_account_id:
                    move_vals['line_ids'].append(
                        (0, 0, {
                            'account_id': line.deb_account.id,  # Debit account from each line
                            'name': line.remarks,
                            'debit': line.amount,  # Debit amount from each line
                            'credit': 0.0,
                        })
                    )

                # Add a single credit entry for the total amount of all debit lines
                move_vals['line_ids'].append(
                    (0, 0, {
                        'account_id': voucher.deb_payment_journal_id.default_account_id.id,
                        'name': _('Debit Voucher %s') % voucher.name,
                        'debit': 0.0,
                        'credit': sum(line.amount for line in voucher.deb_account_id)
                    })
                )

            elif voucher.voucher_type == 'credit_voucher':
                total_credit_amount = 0.0
                for line in voucher.account_id:
                    move_vals['line_ids'].append(
                        (0, 0, {
                            'account_id': line.credit_account.id,  # Credit account from each line
                            'name': line.remarks,
                            'debit': 0.0,
                            'credit': line.amount,
                        })
                    )
                    total_credit_amount += line.amount

                # Single debit entry for the total amount
                move_vals['line_ids'].append(
                    (0, 0, {
                        'account_id': voucher.payment_journal_id.default_account_id.id,  # Bank or cash account
                        'name': _('Credit Voucher %s') % voucher.name,
                        'debit': total_credit_amount,  # Total debit amount
                        'credit': 0.0,
                    })
                )
            elif voucher.voucher_type == 'transfer_voucher':
                # For Transfer Voucher: Debit one account, Credit another account
                move_vals['line_ids'] = [
                    # Debit entry for the transfer from account
                    (0, 0, {
                        'account_id': voucher.to_journal_id.default_account_id.id,  # From account
                        'name': _('Transfer Voucher %s') % voucher.name,
                        'debit': voucher.amount,
                        'credit': 0.0,
                    }),
                    # Credit entry for the transfer to account
                    (0, 0, {
                        'account_id': voucher.from_journal_id.default_account_id.id,  # To account
                        'name': _('Transfer Voucher %s') % voucher.name,
                        'debit': 0.0,
                        'credit': voucher.amount,
                    }),
                ]



            elif voucher.voucher_type == 'journal_voucher':

                move_vals['line_ids'] = []

                for line in voucher.jv_line_ids:

                    if line.debit > 0:
                        move_vals['line_ids'].append(

                            (0, 0, {

                                'account_id': line.account_id.id,  # From account (debit)

                                'name': _('Journal Voucher %s') % voucher.name,

                                'debit': line.debit,

                                'credit': 0.0,

                            })

                        )

                    # Create a credit entry only if credit > 0

                    if line.credit > 0:
                        move_vals['line_ids'].append(

                            (0, 0, {

                                'account_id': line.account_id.id,  # To account (credit)

                                'name': _('Journal Voucher %s') % voucher.name,

                                'debit': 0.0,

                                'credit': line.credit,

                            })

                        )


                total_debit = round(sum(line.debit for line in voucher.jv_line_ids), 2)

                total_credit = round(sum(line.credit for line in voucher.jv_line_ids), 2)

                if total_debit != total_credit:
                    raise UserError(_('The total debit must equal the total credit for a valid journal voucher.'))

            # Create the journal entry
            move = self.env['account.move'].create(move_vals)

            # Post the journal entry
            move.action_post()

            # Optionally update the voucher state to 'posted'
            voucher.state = 'posted'
            voucher.voucher_number = move.id  # Store journal entry reference if needed

    def action_post(self):
        for voucher in self:
            if voucher.state != 'confirm':
                raise UserError(_('Only confirmed vouchers can be posted.'))
            if not voucher.voucher_number:
                voucher.action_create_journal_entry()
            else:
                voucher.voucher_number.action_post()
            voucher.state = 'posted'

    def confirm_voucher(self):
        for voucher in self:
            voucher.state = 'confirm'


    def write(self, vals):
        """Override write to validate after updating lines."""
        result = super(VoucherEntry, self).write(vals)
        self._validate_balanced_entries()  # Call validation after record update
        return result

    @api.constrains('jv_line_ids.debit', 'jv_line_ids.credit')
    def _validate_balanced_entries(self):
        """Ensure that the total debit equals total credit across all journal lines."""
        for voucher in self:
            total_debit = sum(line.debit for line in voucher.jv_line_ids)
            total_credit = sum(line.credit for line in voucher.jv_line_ids)

            if round(total_debit, 2) != round(total_credit, 2):
                raise ValidationError(_("The voucher entries are not balanced. Debit and Credit must be equal. "
                                        "Debit: %s, Credit: %s" % (total_debit, total_credit)))

    @api.depends('deb_account_id.amount', 'account_id.amount', 'voucher_type')
    def _compute_total_amount(self):
        for record in self:
            if record.voucher_type == 'debit_voucher':
                record.amount = sum(line.amount for line in record.deb_account_id)
            elif record.voucher_type == 'credit_voucher':
                record.amount = sum(line.amount for line in record.account_id)
            elif record.voucher_type == 'transfer_voucher':
                record.amount = record.amount
            else:
                record.amount = 0.0

    def approve_voucher(self):
        for record in self:
            if record.voucher_type == 'credit_voucher' and not record.account_id:
                raise ValidationError(
                    _("For Credit Voucher, an Account Invoice must be added. Please add an account to proceed.")
                )
            elif record.voucher_type == 'debit_voucher' and not record.deb_account_id:
                raise ValidationError(
                    _("For Debit Voucher, a Debit Account must be added. Please add a debit account to proceed.")
                )
            elif record.voucher_type == 'transfer_voucher' and not record.from_journal_id:
                raise ValidationError(
                    _("For Transfer Voucher, a Transfer Account must be added. Please add a debit account to proceed.")
                )
            elif record.voucher_type == 'journal_voucher' and not record.jv_line_ids:
                raise ValidationError(
                    _("For Journal Voucher, a Transfer Account must be added. Please add a debit account to proceed.")
                )

            approval_config = self.env["approval.config"].search([("approval_type", "=", 'voucher')], limit=1)
            if not approval_config:
                raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))

            current_stage_sequence = record.stage_id.sequence

            next_stage = self.env['approval.line'].sudo().search(
                [
                    ('config_id', '=', approval_config.id),
                    ('sequence', '>', current_stage_sequence),
                ],
                order='sequence asc',
                limit=1
            )

            history_data = {
                'action_type': 'authorized',
                'voucher_id': record.id,
                'stage_id': record.stage_id.id,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now()
            }

            if next_stage and self.env.user in record.stage_id.user_ids:
                final_stage = approval_config.approval_line_ids.filtered(lambda line: line.is_final())
                record.write({'stage_id': next_stage.id, 'state': 'confirm'})
                record.state = 'confirm'
                self.env['voucher.approval.history'].create(history_data)
            elif next_stage and self.env.user not in next_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")
            elif record.state == 'confirm':
                record.action_create_journal_entry()
                self.env['voucher.approval.history'].create(history_data)
            else:
                raise ValidationError(_("No Approval Remaining"))

    def action_draft(self):
        for voucher in self:
            if voucher.state != 'posted':
                raise UserError(_('Only posted vouchers can be reset to draft.'))

            if voucher.voucher_number and voucher.voucher_number.state == 'posted':
                voucher.voucher_number.button_draft()

            first_stage = self.env["approval.line"].search(
                [('config_id.approval_type', '=', 'voucher')],
                order="sequence asc",
                limit=1
            )

            if not first_stage:
                raise ValidationError(_("No approval stages found for voucher approval."))

            voucher.state = 'draft'
            voucher.stage_id = first_stage.id

    def send_back_note(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Send Back Note'),
            'res_model': 'sent.back.wizard.voucher',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'voucher_id': self.id,
            },
        }


class JournalVoucherEntry(models.Model):
    _name = 'journal.voucher.entry'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'analytic.mixin']
    _description = 'Journal Voucher Entry on Brac'

    account_id = fields.Many2one('account.account', string="Account", required=True)
    partner_id = fields.Many2one('res.partner', string='Partner')
    name = fields.Char(string='Label')

    balance = fields.Float(compute='_compute_balance', store=True)
    is_storno = fields.Boolean(string='Is Storno', default=False)

    voucher_id = fields.Many2one(
        comodel_name='voucher.entry',
        string="Voucher Entry",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )

    company_id = fields.Many2one(
        'res.company', string="Company", store=True, readonly=False, index=True, required=False
    )

    company_currency_id = fields.Many2one(
        comodel_name='res.currency', string='Company Currency',
        related='voucher_id.company_id.currency_id', store=True, readonly=True
    )

    debit = fields.Monetary(
        string='Debit', store=True,
        currency_field='company_currency_id',
        required=False
    )

    credit = fields.Monetary(
        string='Credit', store=True,
        currency_field='company_currency_id',
        required=False
    )

    balance = fields.Monetary(
        string='Balance', compute='_compute_balance',
        currency_field='company_currency_id', store=True
    )

    currency_id = fields.Many2one(
        comodel_name='res.currency', string='Currency',
        compute='_compute_currency_id', store=True, readonly=False
    )

    @api.depends('debit', 'credit')
    def _compute_balance(self):
        for line in self:
            line.balance = line.debit - line.credit

    @api.depends('balance', 'voucher_id.is_storno')
    def _compute_debit_credit(self):
        for line in self:
            if not line.is_storno:
                line.debit = line.balance if line.balance > 0.0 else 0.0
                line.credit = -line.balance if line.balance < 0.0 else 0.0
            else:
                line.debit = line.balance if line.balance < 0.0 else 0.0
                line.credit = -line.balance if line.balance > 0.0 else 0.0

    @api.depends('voucher_id.company_id')
    def _compute_currency_id(self):
        """Compute currency_id based on the company_id from the parent (voucher_id)."""
        for record in self:
            if record.voucher_id and record.voucher_id.company_id:
                # Access the currency_id from the parent company's currency
                record.currency_id = record.voucher_id.company_id.currency_id
            else:
                record.currency_id = False

    @api.depends('debit', 'credit')
    def _compute_balance(self):
        """Compute the balance of the journal line."""
        for line in self:
            line.balance = line.debit - line.credit

    @api.constrains('debit', 'credit')
    def _check_debit_credit(self):
        """Ensure that both debit and credit are not filled at the same time."""
        for line in self:
            if line.debit and line.credit:
                raise ValidationError(_("You cannot have both Debit and Credit values filled at the same time."))
            if not line.debit and not line.credit:
                raise ValidationError(_("Either a Debit or Credit value must be filled."))

    @api.onchange('debit')
    def _onchange_debit(self):
        """Ensure that when a debit is entered, credit is cleared."""
        for line in self:
            if line.debit:
                line.credit = 0.0  # Set credit to 0 when debit is entered

    @api.onchange('credit')
    def _onchange_credit(self):
        """Ensure that when a credit is entered, debit is cleared."""
        for line in self:
            if line.credit:
                line.debit = 0.0  # Set debit to 0 when credit is entered


class DebitLinesEntry(models.Model):
    _name = 'debit.line.entry'
    _description = 'Debit Voucher Line Entry'

    voucher_id = fields.Many2one(
        comodel_name='voucher.entry',
        string="Voucher Reference",
        required=True,
        ondelete='restrict',
        index=True,
        copy=False
    )
    deb_account = fields.Many2one('account.account', string="Debit Account")

    remarks = fields.Text(
        string='Remarks',
        translate=True
    )

    amount = fields.Float(string="Amount", tracking=True)


class CreditLinesEntry(models.Model):
    _name = 'credit.line.entry'
    _description = 'Credit Voucher Line Entry'

    voucher_id = fields.Many2one(
        comodel_name='voucher.entry',
        string="Voucher Reference",
        required=True,
        ondelete='restrict',
        index=True,
        copy=False
    )
    credit_account = fields.Many2one('account.account', string="Credit Account")

    remarks = fields.Text(
        string='Remarks',
        translate=True
    )

    amount = fields.Float(string="Amount", tracking=True)


class VoucherApproval(models.Model):
    _name = 'voucher.approval.history'
    _rec_name = 'voucher_id'
    _description = 'Approval History'

    date = fields.Datetime('Date', default=fields.Datetime.now)
    stage_id = fields.Many2one('approval.line', string='Approval Stage')
    user_id = fields.Many2one('res.users', 'User', default=lambda self: self.env.user)
    action_type = fields.Selection(
        [
            ('authorized', 'Authorized'),
            ('sent_back', 'Sent Back'),
            ('review', 'Review')
        ],
        required=True
    )
    voucher_id = fields.Many2one(
        comodel_name='voucher.entry',
        string="Voucher Reference",
        required=True,
        ondelete='restrict',
        index=True,
        copy=False
    )
    note = fields.Text('Note', translate=True)


class ApprovalLine(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(selection_add=[('voucher', 'Voucher')], ondelete={'voucher': 'set default'})
