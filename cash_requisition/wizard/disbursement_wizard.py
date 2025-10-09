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
        domain=[('type', 'in', ('bank', 'cash'))],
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

        if not self.journal_id:
            raise UserError(_("Please select a journal!"))

        cc_current_account = self.requesting_cc_id.current_account_id
        if not cc_current_account:
            raise UserError(_("Chilling Center has no current account!"))

        move = self.env['account.move'].sudo().create({
            'journal_id': self.journal_id.id,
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
                    'account_id': self.journal_id.default_account_id.id,
                    'credit': self.amount_to_disburse,
                    'debit': 0,
                    'name': f'Disbursement for Master Cash Requisition - {self.bulk_requisition_id.name}',
                    'company_id': self.company_id.id,
                    'bulk_cash_requisition_id': self.bulk_requisition_id.id
                })
            ]
        })

        move.action_post()
        self.bulk_requisition_id.sudo().write({'state': 'done'})
