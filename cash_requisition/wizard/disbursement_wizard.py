from odoo import models, fields, api, _
from odoo.exceptions import UserError


class DisbursementWizard(models.TransientModel):
    _name = 'disbursement.wizard'
    _description = 'Disbursement Wizard'

    def get_default_company(self):
        return self.env['res.company'].sudo().search([('is_head_office', '=', True)])

    bulk_requisition_id = fields.Many2one(
        'bulk.cash.requisition',
        string='Master Requisition Reference',
    )
    disbursement_date = fields.Date(
        string='Disbursement Date',
        required=True,
        default=fields.Date.context_today,
    )
    requesting_cc_id = fields.Many2one(
        'res.company',
        string='Requesting Chilling Center',
    )
    amount_to_disburse = fields.Monetary(
        string='Amount to Disburse',
        required=True,
    )

    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        related='requesting_cc_id.currency_id',
        readonly=True,
    )

    disbursement_from = fields.Selection(
        [('bdfp', 'BDFP'), ('brac', 'BRAC')],
        string='Disbursement By',
        default='bdfp',
        required=True
    )

    journal_id = fields.Many2one(
        'account.journal',
        string='Journal',
    )

    company_id = fields.Many2one(
        'res.company',
        string='Head Office',
        required=True,
        readonly=True,
        default=get_default_company
    )

    @api.model
    def default_get(self, fields_list=None):
        res = super(DisbursementWizard, self).default_get(fields_list)
        active_id = self.env.context.get('active_id')
        active_model = self.env.context.get('active_model')
        record = self.env[active_model].browse(active_id)

        if record:
            res['requesting_cc_id'] = record.chilling_center_id.id
            res['amount_to_disburse'] = record.final_amount

        return res

    def button_confirm(self):
        self.ensure_one()

        if not self.journal_id and self.disbursement_from == 'bdfp':
            raise UserError(_("Please select a journal!"))

        cc_current_account = self.requesting_cc_id.current_account_id
        if not cc_current_account:
            raise UserError(_("Chilling Center has no current account!"))

        brac_cr_account = self.company_id.brac_cash_requisition_account_id

        if self.disbursement_from == 'brac' and not brac_cr_account:
            raise UserError(_("BRAC has no cash requisition account configured!"))

        if self.amount_to_disburse <= 0:
            raise UserError(_("Amount to disburse must be greater than zero!"))

        move = self.env['account.move'].sudo().create({
            'journal_id': self.journal_id.id if self.disbursement_from == 'bdfp' else self.company_id.cash_requisition_journal_id.id,
            'date': self.disbursement_date,
            'ref': f'Disbursement for Master Cash Requisition - {self.bulk_requisition_id.name}',
            'company_id': self.company_id.id,
            'bulk_cash_requisition_id': self.bulk_requisition_id.id,
            'line_ids': [
                (0, 0, {
                    'account_id': cc_current_account.id,
                    'debit': self.amount_to_disburse,
                    'credit': 0,
                    'name': f'Disbursement for Master Cash Requisition - {self.bulk_requisition_id.name}',
                    'company_id': self.company_id.id,
                    'bulk_cash_requisition_id': self.bulk_requisition_id.id
                }),
                (0, 0, {
                    'account_id': self.journal_id.default_account_id.id if self.disbursement_from == 'bdfp' else brac_cr_account.id,
                    'credit': self.amount_to_disburse,
                    'debit': 0,
                    'name': f'Disbursement for Master Cash Requisition - {self.bulk_requisition_id.name}',
                    'company_id': self.company_id.id,
                    'bulk_cash_requisition_id': self.bulk_requisition_id.id
                })
            ]
        })

        move.action_post()
        self.bulk_requisition_id.sudo().write({'state': 'done', 'received_amount': self.amount_to_disburse})


class SendingWizard(models.TransientModel):
    _name = 'sending.wizard'
    _description = 'Sending Wizard'

    cash_requisition_id = fields.Many2one(
        'cash.requisition',
        string='Cash Requisition Reference',
    )
    sending_date = fields.Date(
        string='Sending Date',
        default=fields.Date.context_today,
    )

    requesting_chilling_center_id = fields.Many2one(
        'res.company',
        string='Requesting Chilling Center',
        related='cash_requisition_id.chilling_center_id',
    )

    amount_to_send = fields.Monetary(
        string='Amount to Send'
    )

    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        related='requesting_chilling_center_id.currency_id',
        readonly=True,
    )

    sending_cc_id = fields.Many2one(
        'res.company',
        string='Sending Chilling Center',
    )

    sending_journal_id = fields.Many2one(
        'account.journal',
        string='Journal',
    )

    receiving_journal_id = fields.Many2one(
        'account.journal',
        string='Receiving Journal',
    )

    def button_confirm(self):
        self.ensure_one()

        if not self.sending_date or not self.sending_journal_id or not self.receiving_journal_id:
            raise UserError(_("Please select a date and journals to Send!"))

        if self.amount_to_send <= 0:
            raise UserError(_("Amount to send must be greater than zero!"))

        ho = self.env['res.company'].sudo().search([('is_head_office', '=', True)])
        if not ho:
            raise UserError(_("Head Office not found!"))

        ho_current_account = ho.current_account_id
        if not ho_current_account:
            raise UserError(_("Head Office Current Account not found!"))

        move = self.env['account.move'].sudo().create({
            'journal_id': self.sending_journal_id.id,
            'date': self.sending_date,
            'ref': f'Sending to - {self.requesting_chilling_center_id.name} for Master Cash Requisition - {self.cash_requisition_id.bulk_requisition_id.name}',
            'company_id': self.sending_cc_id.id,
            'cash_requisition_id': self.cash_requisition_id.id,
            'line_ids': [
                (0, 0, {
                    'account_id': ho_current_account.id,
                    'debit': self.amount_to_send,
                    'credit': 0,
                    'name': f'Sending to - {self.requesting_chilling_center_id.name} for Master Cash Requisition - {self.cash_requisition_id.bulk_requisition_id.name}',
                    'company_id': self.sending_cc_id.id,
                    'cash_requisition_id': self.cash_requisition_id.id,
                }),
                (0, 0, {
                    'account_id': self.sending_journal_id.default_account_id.id,
                    'credit': self.amount_to_send,
                    'debit': 0,
                    'name': f'Sending to - {self.requesting_chilling_center_id.name} for Master Cash Requisition - {self.cash_requisition_id.bulk_requisition_id.name}',
                    'company_id': self.sending_cc_id.id,
                    'cash_requisition_id': self.cash_requisition_id.id,
                })
            ]
        })

        move.action_post()
        self.cash_requisition_id.sudo().write({
            'sending_journal_id': self.sending_journal_id.id,
            'sending_date': self.sending_date,
            'receiving_date': self.sending_date,
            'receiving_amount': self.amount_to_send,
            'journal_id': self.receiving_journal_id.id,
        })

        self.cash_requisition_id.sending_cc_id = self.sending_cc_id
        self.cash_requisition_id.with_context({'sending_cc_id': self.sending_cc_id.id}).sudo().button_receive()
        self.cash_requisition_id.state = 'received'
        try:
            self.cash_requisition_id.sudo().action_send_mail()
        except:
            self.cash_requisition_id.message_post(body=_("Email failed to send!"))


