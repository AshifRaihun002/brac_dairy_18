from odoo import api, fields, models, _
from odoo.exceptions import UserError


class AdjustmentLines(models.Model):
    _name = 'adjustment.line'
    _description = 'Advance Lines'

    name = fields.Char(string='Adjustment No.', readonly=True)
    date = fields.Date(string="Date", required=True, help="Date of the Adjustment")
    amount = fields.Float(string="Amount", help="Amount of the Adjustment")
    status = fields.Selection([('due', 'Due'), ('adjusted', 'Adjusted')], string="Status")
    advance_id = fields.Many2one('advance.third.party', string="Adjustment")
    company_id = fields.Many2one('res.company', string="Company", related='advance_id.company_id', store=True)

    def auto_adjust_due_lines(self):
        due_lines = self.sudo().search([('status', '=', 'due'), ('date', '<=', fields.Date.today()), ('advance_id.state', '=', 'paid')])

        for line in due_lines:
            if not line.advance_id.journal_id or not line.advance_id.debit_account_id or not line.advance_id.expense_account_id:
                continue

            move_vals = {
                'name': '/',
                'ref': f"Adjustment for {line.name}",
                'date': fields.Date.context_today(self),
                'journal_id': line.advance_id.journal_id.id,
                'advance_to_third_party_id': line.advance_id.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': line.advance_id.expense_account_id.id,
                        'name': f"Adjustment for {line.name}",
                        'debit': line.amount,
                        'credit': 0.0,
                    }),
                    (0, 0, {
                        'account_id': line.advance_id.debit_account_id.id,
                        'name': f"Adjustment for {line.name}",
                        'debit': 0.0,
                        'credit': line.amount,
                    }),
                ],
            }

            move = self.env['account.move'].sudo().create(move_vals)
            move.action_post()

            line.status = 'adjusted'

            line.advance_id.message_post(body=_(
                f"Adjustment done automatically for {line.name} on {fields.Date.today()}."
            ))
