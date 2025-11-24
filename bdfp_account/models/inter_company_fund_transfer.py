from odoo import api, fields, models, _
from odoo.exceptions import UserError


class InterCompanyFundTransfer(models.Model):
    _name = "inter.company.fund.transfer"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Inter Company Fund Transfer'
    _order = 'id desc'

    name = fields.Char(string='Transfer No.', required=True, copy=False, readonly=True, default='New')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, tracking=True)
    date = fields.Date(string='Transfer Date', default=fields.Date.context_today, tracking=True)
    state = fields.Selection([('draft', 'Draft'), ('confirm', 'Confirm'), ('sent', 'Sent'), ('received', 'Received'),
                              ('cancel', 'Cancelled')], default='draft', string="Status", tracking=True, copy=False)
    destination_company_id = fields.Many2one('res.company', string='Receiving Company', tracking=True)
    notes = fields.Text(string="Notes", tracking=True)
    journal_id = fields.Many2one('account.journal', string='Sending Journal', tracking=True, check_company=True)
    receiving_journal_id = fields.Many2one('account.journal', string='Receiving Journal', tracking=True)
    amount = fields.Float(string='Amount', tracking=True)
    account_move_ids = fields.One2many('account.move', 'inter_company_fund_transfer_id', string='Journal Entries')
    move_count = fields.Integer(compute='_compute_move_count', string='Number of Journal Entries', store=True)

    @api.depends('account_move_ids')
    def _compute_move_count(self):
        for record in self:
            record.move_count = len(record.account_move_ids) if record.account_move_ids else 0

    def action_view_move(self):
        self.ensure_one()
        return {
            'domain': [('id', 'in', self.account_move_ids.ids)],
            'name': _('Journal Entries'),
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'type': 'ir.actions.act_window',
        }

    def unlink(self):
        for record in self:
            if record.state != 'draft':
                raise UserError(_("You can only delete a draft record!"))

        return super().unlink()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals['name'] = self.env['ir.sequence'].next_by_code('inter.company.fund.transfer') or _('New')

        return super(InterCompanyFundTransfer, self).create(vals_list)


    def button_confirm(self):
        for record in self:
            if record.state == 'draft':
                record.state = 'confirm'

    def button_send(self):
        for record in self:
            if not record.state == 'confirm':
                raise UserError(_("Only confirm records can be sent!"))

            if not self.journal_id:
                raise UserError("Sending Journal not found!")

            if record.amount <= 0:
                raise UserError("Amount must be greater than zero!")

            ho = self.env['res.company'].search([('is_head_office', '=', True)])
            ho_current_account = ho.current_account_id
            if not ho or not ho_current_account:
                raise UserError("Head Office or Head Office Current Account not found!")

            move = self.env['account.move'].sudo().create({
                'date': self.date,
                'journal_id': self.journal_id.id,
                'ref': f"Fund Transfer for {self.company_id.name} - {self.name}",
                'company_id': self.company_id.id,
                'inter_company_fund_transfer_id': self.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': ho_current_account.id,
                        'debit': self.amount,
                        'credit': 0,
                        'company_id': self.company_id.id,
                        'name': f"Fund Transfer for {self.company_id.name} - {self.name}",
                    }),
                    (0, 0, {
                        'account_id': self.journal_id.default_account_id.id,
                        'debit': 0,
                        'credit': self.amount,
                        'company_id': self.company_id.id,
                        'name': f"Fund Transfer for {self.company_id.name} - {self.name}",
                    }),
                ]
            })
            move.sudo().action_post()

            record.state = 'sent'

    def button_receive(self):
        for record in self:
            if not record.state == 'sent':
                raise UserError(_("Only sent records can be received!"))

            if not self.receiving_journal_id:
                raise UserError("Receiving Journal not found!")

            ho = self.env['res.company'].search([('is_head_office', '=', True)])
            ho_current_account = ho.current_account_id
            ho_journal = self.env['ir.config_parameter'].sudo().get_param('bdfp_account.fund_transfer_journal_id')
            ho_journal_id = self.env['account.journal'].sudo().search([('id', '=', int(ho_journal))])
            if not ho or not ho_current_account or not ho_journal:
                raise UserError("Head Office or Head Office Current Account or Head Office Journal not found!")

            cc1_current_account = self.company_id.current_account_id
            cc2_current_account = self.destination_company_id.current_account_id
            if not cc1_current_account or not cc2_current_account:
                raise UserError("Current Account not found!")

            move = self.env['account.move'].sudo().create({
                'date': self.date,
                'journal_id': self.receiving_journal_id.id,
                'ref': f"Fund Receive for {self.destination_company_id.name} - {self.name}",
                'company_id': self.destination_company_id.id,
                'inter_company_fund_transfer_id': self.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': self.journal_id.default_account_id.id,
                        'debit': self.amount,
                        'credit': 0,
                        'company_id': ho.id,
                        'name': f"Head Office Settlement for Fund Transfer {self.name}",
                    }),
                    (0, 0, {
                        'account_id': ho_current_account.id,
                        'debit': 0,
                        'credit': self.amount,
                        'company_id': ho.id,
                        'name': f"Head Office Settlement for Fund Transfer {self.name}",
                    }),
                ]
            })
            move.sudo().action_post()

            ho_move = self.env['account.move'].sudo().create({
                'date': self.date,
                'journal_id': ho_journal_id.id,
                'ref': f"Head Office Settlement for Fund Transfer {self.name}",
                'company_id': ho.id,
                'inter_company_fund_transfer_id': self.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': cc2_current_account.id,
                        'debit': self.amount,
                        'credit': 0,
                        'company_id': self.destination_company_id.id,
                        'name': f"Fund Receive for {self.destination_company_id.name} - {self.name}",
                    }),
                    (0, 0, {
                        'account_id': cc1_current_account.id,
                        'debit': 0,
                        'credit': self.amount,
                        'company_id': self.destination_company_id.id,
                        'name': f"Fund Receive for {self.destination_company_id.name} - {self.name}",
                    }),
                ]
            })
            ho_move.sudo().action_post()

            record.state = 'received'

    def button_cancel(self):
        for record in self:
            record.state = 'cancel'
