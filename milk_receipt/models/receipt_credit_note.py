from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import datetime

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    factory_receivable_account_id = fields.Many2one('account.account', string='Factory Receivable Account',config_parameter='milk_receipt.factory_receivable_account_id')

class AccountMove(models.Model):
    _inherit = 'account.move'

    receipt_credit_note_line_id = fields.Many2one('receipt.credit.note.line', string='Receipt Credit Note Line')

class ReceiptCreditNoteLine(models.Model):
    _name = 'receipt.credit.note.line'
    _description = 'Receipt Credit Note Line'
    receipt_credit_note_id = fields.Many2one('receipt.credit.note', string='Receipt Credit Note')
    chilling_center_id = fields.Many2one('res.company', string='Chilling Center')
    date = fields.Date(string='Date')
    name = fields.Char(string='Name')
    vendor_bill_ids = fields.One2many('account.move', 'receipt_credit_note_line_id', string='Bills')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('receipt.credit.note.line.seq') or 'New'
        return super(ReceiptCreditNoteLine, self).create(vals_list)

    quantity = fields.Float(string='Quantity')
    avg_price = fields.Float(string='Average Price')
    amount = fields.Float(string='Amount')
    cc_move_id = fields.Many2one('account.move', string='CC Move')


class ReceiptCreditNote(models.Model):
    _name = 'receipt.credit.note'
    _description = 'Receipt Credit Note'

    line_ids = fields.One2many('receipt.credit.note.line', 'receipt_credit_note_id', string='Receipt Credit Note Lines')
    name = fields.Char(string='Name', default='New', copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('receipt.credit.note.seq') or 'New'
        return super(ReceiptCreditNote, self).create(vals_list)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
        ('settled', 'Settled')
    ], string='State', default='draft')
    from_date = fields.Date(string='From Date')
    to_date = fields.Date(string='To Date')
    quantity = fields.Float(string='Quantity')
    total_amount = fields.Float(string='Total Amount')
    unloading_ids = fields.Many2many('milk.unloading', string='Unloading')
    vendor_bill_ids = fields.Many2many('account.move', string='Vendor Bill')
    journal_id = fields.Many2one('account.journal', string='Journal')
    factory_move_id = fields.Many2one('account.move', string='Factory Move')
    ho_move_id = fields.Many2one('account.move', string='HO Move')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

    def action_generate(self):
        unloade_sudo = self.env['milk.unloading'].sudo()
        for record in self:
            record.line_ids.unlink()
            from_date_time = datetime.combine(record.from_date, datetime.min.time())
            to_date_time = datetime.combine(record.to_date, datetime.max.time())
            unloading_ids = unloade_sudo.search(
                [('unloading_date_time', '>=', from_date_time), ('unloading_date_time', '<=', to_date_time),
                 ('state', 'in', ['validate'])])
            record.vendor_bill_ids = unloading_ids.vendor_bills.filtered(lambda x: x.state == 'posted' and x.payment_state == 'not_paid')
            record.unloading_ids = unloading_ids
            line_dicts = {}
            for bills in record.vendor_bill_ids:
                if not line_dicts.get(bills.chilling_center_id):
                    line_dicts[bills.chilling_center_id] = {
                        'quantity': 0,
                        'amount': 0
                    }
                line_dicts[bills.chilling_center_id]['quantity'] += sum(bills.invoice_line_ids.mapped('quantity'))
                line_dicts[bills.chilling_center_id]['amount'] += bills.amount_residual
                line_dicts[bills.chilling_center_id]['date'] = bills.date
                line_dicts[bills.chilling_center_id]['name'] = bills.name
                if not line_dicts[bills.chilling_center_id].get('vendor_bill_ids'):
                    line_dicts[bills.chilling_center_id]['vendor_bill_ids'] = []
                line_dicts[bills.chilling_center_id]['vendor_bill_ids'].append(bills.id)

            line_create_vals = []
            line_sudo = self.env['receipt.credit.note.line'].sudo()
            for chilling_center_id, values in line_dicts.items():
                line = line_sudo.create({
                    'receipt_credit_note_id': record.id,
                    'chilling_center_id': chilling_center_id.id,
                    'date': values.get('date', fields.Date.today()),
                    'name': values.get('name', ''),
                    'amount': values.get('amount', 0.0),
                    'quantity': values.get('quantity', 0.0),
                    'avg_price': values.get('amount', 0.0) / values.get('quantity', 0.0),
                    'vendor_bill_ids': [(6, 0, values.get('vendor_bill_ids', []))],
                })
                line_create_vals.append(line.id)
            if line_create_vals:
                record.line_ids = [(6, 0, line_create_vals)]
            record.quantity = sum(line.quantity for line in record.line_ids)
            record.total_amount = sum(line.amount for line in record.line_ids)

    def _create_factory_account_move(self):
        self.ensure_one()
        head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)

        if not head_office:
            raise UserError(_("Head Office not found!"))

        ho_current_account = head_office.current_account_id
        if not self.journal_id:
            raise UserError(_("Please set a Factory Journal before creating a journal entry."))

        if not ho_current_account:
            raise UserError(_("Ho Current Account not found"))

        if not self.line_ids:
            raise UserError(_("You cannot create a journal entry with no lines."))

        move_lines = []
        total_credit = self.total_amount
        total_debit = 0.0

        for line in self.line_ids:
            if not line.chilling_center_id:
                raise UserError(_("A line is missing its Chilling Center."))

            partner = line.chilling_center_id.partner_id
            payable_account = partner.property_account_payable_id

            if not payable_account:
                raise UserError(_("Cannot find a Payable Account for Chilling Center '%s'.") % partner.name)

            move_lines.append((0, 0, {
                'name': _("Payable for CC: %s") % partner.name,
                'partner_id': partner.id,
                'account_id': payable_account.id,
                'company_id': self.company_id.id,
                'debit': line.amount,
                'credit': 0.0,
            }))
            total_debit += line.amount

        # Create Credit line (Total Amount)
        move_lines.append((0, 0, {
            'name': _("Total Receipt Credit Note"),
            'account_id': ho_current_account.id,
            'company_id': self.company_id.id,
            'debit': 0.0,
            'credit': self.total_amount,
        }))

        move_vals = {
            'journal_id': self.journal_id.id,
            'date': self.to_date or fields.Date.today(),
            'ref': self.name,
            'line_ids': move_lines,
            'company_id': self.company_id.id,
        }
        move = self.env['account.move'].create(move_vals)

        move.action_post()

        domain = [
            ('parent_state', '=', 'posted'),
            ('account_type', 'in', ('asset_receivable', 'liability_payable')),
            ('reconciled', '=', False),
        ]

        factory_move_payable = move.line_ids.filtered_domain(domain)
        for line in self.line_ids:
            for vb in line.vendor_bill_ids:
                bill_payable_lines = vb.line_ids.filtered_domain(domain)
                for account in bill_payable_lines.account_id:
                    (factory_move_payable + bill_payable_lines) \
                        .filtered_domain([('account_id', '=', account.id), ('reconciled', '=', False)]) \
                        .reconcile()


        ho_move_lines = []
        for line in self.line_ids:
            if not line.chilling_center_id:
                raise UserError(_("A line is missing its Chilling Center."))

            cc = line.chilling_center_id
            current_account_cc = cc.current_account_id
            if not current_account_cc:
                raise UserError(_("Cannot find a Current Account for Chilling Center '%s'.") % cc.name)

            ho_move_lines.append((0, 0, {
                'name': _("Current Account: %s") % cc.name,
                'partner_id': cc.partner_id.id,
                'account_id': current_account_cc.id,
                'company_id': head_office.id,
                'debit': 0.0,
                'credit': line.amount,
            }))
            total_debit += line.amount

        ho_move_lines.append((0, 0, {
            'name': _("Total Receipt Credit Note"),
            'account_id': self.company_id.current_account_id.id,
            'debit': self.total_amount,
            'company_id': head_office.id,
            'credit': 0.0,
        }))
        ho_journal = self.env['account.journal'].sudo().search(
            [('company_id', '=', head_office.id), ('type', '=', 'general')], limit=1)
        if not ho_journal:
            raise UserError(_("Ho General Journal not found"))

        ho_move = self.env['account.move'].sudo().create({
            'journal_id': ho_journal.id,
            'date': self.to_date or fields.Date.today(),
            'ref': self.name,
            'company_id': head_office.id,
            'line_ids': ho_move_lines,
        })
        ho_move.action_post()

        return move, ho_move

    def _create_chilling_center_moves(self):
        self.ensure_one()
        head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)
        if not head_office:
            raise UserError(_("Head Office not found!"))

        ho_current_account = head_office.current_account_id
        if not self.journal_id:
            raise UserError(_("Please set a Chilling Center Journal before creating journal entries."))

        if not ho_current_account:
            raise UserError(
                _("HO current account not found") % self.chilling_center_journal_id.name)

        for line in self.line_ids:
            if not line.chilling_center_id:
                raise UserError(_("A line is missing its Chilling Center."))

            if line.cc_move_id:
                continue  # Already has a move

            partner = line.chilling_center_id.partner_id
            receivable_account_id = self.env['ir.config_parameter'].sudo().get_param(
                'milk_receipt.factory_receivable_account_id', default=False)
            if not receivable_account_id:
                raise UserError(_("Factory Receivable Account not set in configuration parameters."))

            receivable_account = self.env['account.account'].sudo().browse(int(receivable_account_id))

            if not receivable_account:
                raise UserError(_("Cannot find a Receivable Account for Chilling Center '%s'.") % partner.name)

            move_lines = [
                (0, 0, {
                    'name': _("Factory Receivable: %s") % partner.name,
                    'account_id': ho_current_account.id,
                    'debit': line.amount,
                    'credit': 0.0,
                    'company_id': line.chilling_center_id.id
                }),
                # Credit line
                (0, 0, {
                    'name': _("Receivable for CC %s") % partner.name,
                    'partner_id': partner.id,
                    'account_id': receivable_account.id,
                    'debit': 0.0,
                    'credit': line.amount,
                    'company_id': line.chilling_center_id.id
                })
            ]
            cc_journal = self.env['account.journal'].sudo().search(
                [('company_id', '=', line.chilling_center_id.id), ('type', '=', 'general')], limit=1)
            if not cc_journal:
                raise UserError(_("CC General Journal not found"))
            move_vals = {
                'journal_id': cc_journal.id,
                'date': line.date or self.to_date or fields.Date.today(),
                'ref': _("%s - %s") % (self.name, partner.name),
                'line_ids': move_lines,
                'company_id': line.chilling_center_id.id,
            }
            move = self.env['account.move'].create(move_vals)
            move.action_post()

            line.write({'cc_move_id': move.id})
            domain = [
                ('parent_state', '=', 'posted'),
                ('account_type', 'in', ('asset_receivable', 'liability_payable')),
                ('reconciled', '=', False),
            ]

            move_payable = move.line_ids.filtered_domain(domain)
            for vb in line.vendor_bill_ids:
                bill_payable_lines = vb.invoice_id.line_ids.filtered_domain(domain)
                for account in bill_payable_lines.account_id:
                    (move_payable + bill_payable_lines) \
                        .filtered_domain([('account_id', '=', account.id), ('reconciled', '=', False)]) \
                        .reconcile()

        return True

    def create_journal_entry(self):
        """
        Action button to create all journal entries and confirm the record.
        """
        for record in self:
            if record.factory_move_id:
                raise UserError(_("This record already has a journal entry."))

            if not record.line_ids:
                record.action_generate()
                if not record.line_ids:
                    raise UserError(_("Please generate lines first."))

            # 1. Create the main factory move
            move_factory, ho_move = record._create_factory_account_move()

            # 2. Create the individual chilling center moves
            record._create_chilling_center_moves()

            record.write({
                'factory_move_id': move_factory.id,
                'ho_move_id': ho_move.id,
                'state': 'confirm'
            })

    def action_draft(self):
        """Resets to draft, unlinks all journal entries."""
        for record in self:
            moves_to_clear = record.line_ids.mapped('cc_move_id')
            if record.factory_move_id:
                moves_to_clear |= record.factory_move_id

            if moves_to_clear:
                moves_to_clear.filtered(lambda m: m.state == 'posted').button_draft()
                moves_to_clear.unlink()

            record.write({'state': 'draft'})

    def action_confirm(self):
        for record in self:
            record.state = 'confirm'
