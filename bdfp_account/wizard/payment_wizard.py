from odoo import api, fields, models, _
from odoo.exceptions import UserError


class PaymentWizard(models.TransientModel):
    _name = 'payment.wizard'
    _description = 'Payment Wizard'

    payment_journal_id = fields.Many2one('account.journal', string='Payment Journal',
                                         domain=[('type', 'in', ('bank', 'cash'))], required=True, check_company=True)
    payment_date = fields.Date(string='Payment Date', required=True)
    due_amount = fields.Float(string='Due Amount', readonly=True)
    amount = fields.Float(string='Payment Amount', required=True)
    attp_id = fields.Many2one('advance.third.party', string="Advance To Third Party Ref", readonly=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

    @api.model
    def default_get(self, fields):
        res = super(PaymentWizard, self).default_get(fields)
        if self.env.context.get('default_attp_id'):
            res['attp_id'] = self.env.context['default_attp_id']
            res['due_amount'] = self.env.context['default_due_payment']
        return res

    def button_register_payment(self):
        for rec in self:
            due_amount = rec.due_amount

            if rec.amount > due_amount or rec.amount <= 0:
                raise UserError(_("Payment amount cannot be greater than due amount or less than or equal to zero"))
            if not due_amount:
                raise UserError(_("There are no due amount to register payment"))
            if not rec.payment_journal_id:
                raise UserError(_("Please select a Payment Journal"))

            move_vals = {
                'name': '/',
                'state': 'draft',
                'ref': f"Payment for {rec.attp_id.name}",
                'date': rec.payment_date,
                'journal_id': rec.payment_journal_id.id,
                'advance_to_third_party_id': rec.attp_id.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': rec.attp_id.debit_account_id.id,
                        'name': f"Payment for {rec.attp_id.name}",
                        'debit': rec.amount,
                        'credit': 0.0,
                    }),
                    (0, 0, {
                        'account_id': rec.payment_journal_id.default_account_id.id,
                        'name': f"Payment for {rec.attp_id.name}",
                        'debit': 0.0,
                        'credit': rec.amount,
                    }),
                ],
            }

            move = self.env['account.move'].sudo().create(move_vals)
            move.action_post()

            rec.attp_id.paid_amount += rec.amount

            if rec.attp_id.due_payment == 0:
                rec.attp_id.state = 'paid'

            rec.attp_id.message_post(body=_(
                f"Payment is done for {rec.attp_id.name}!"
            ))


class AdvanceReturnWizard(models.TransientModel):
    _name = 'advance.third.party.return.wizard'
    _description = 'Advance Third Party Return Wizard'

    amount = fields.Float(string='Return Amount', required=True)
    attp_id = fields.Many2one('advance.third.party', string="Advance To Third Party Ref")
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    date = fields.Date(string='Return Date')
    return_journal_id = fields.Many2one('account.journal', string='Return Journal',
                                        domain=[('type', 'in', ('bank', 'cash'))], check_company=True)

    @api.model
    def default_get(self, fields):
        res = super(AdvanceReturnWizard, self).default_get(fields)
        if self.env.context.get('default_attp_id'):
            res['attp_id'] = self.env.context['default_attp_id']
        return res

    def button_return_payment(self):
        self.ensure_one()
        if not self.return_journal_id:
            raise UserError(_("Please select a Payment Journal!"))

        if not self.attp_id.debit_account_id:
            raise UserError(_("Please select a Debit Account!"))

        move_vals = {
            'name': '/',
            'ref': f"Return for {self.attp_id.name}",
            'date': self.date,
            'journal_id': self.return_journal_id.id,
            'advance_to_third_party_id': self.attp_id.id,
            'line_ids': [
                (0, 0, {
                    'account_id': self.attp_id.debit_account_id.id,
                    'name': f"Return for {self.attp_id.name}",
                    'credit': self.amount,
                    'debit': 0.0,
                }),
                (0, 0, {
                    'account_id': self.return_journal_id.default_account_id.id,
                    'name': f"Return for {self.attp_id.name}",
                    'credit': 0.0,
                    'debit': self.amount,
                }),
            ],
        }

        move = self.env['account.move'].sudo().create(move_vals)
        move.action_post()

        self.attp_id.return_amount += self.amount

        self.attp_id.state = 'return'

        self.attp_id.message_post(body=_(
            f"Return is done for {self.attp_id.name}!"
        ))
