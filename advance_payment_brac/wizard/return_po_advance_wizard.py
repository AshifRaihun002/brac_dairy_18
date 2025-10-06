from odoo import models, fields, api, _
from odoo.exceptions import UserError


class AdvancePOReturnWizard(models.TransientModel):
    _name = "advance.po.return.wizard"
    _description = "Return Sale Advance"

    advance_id = fields.Many2one("pasha.advance.management", string="Advance Reference", required=True, readonly=True)
    return_amount = fields.Float(string="Return Amount", required=True)
    advance_type = fields.Selection([
        ('sales', 'Sales'),
        ('purchase', 'Purchase'),
    ], string='Advance Type')
    purchase_process = fields.Selection(
        [
            ('local_purchase', 'Local'),
            ('foreign_purchase', 'Foreign')
        ],
        string='Currency Type',
        default='local_purchase',
        required=True
    )
    local_currency = fields.Float(string="Conversion Rate", default=0.0)


    @api.constrains("return_amount")
    def _check_return_amount(self):
        for rec in self:
            if rec.return_amount <= 0:
                raise UserError(_("Return amount must be greater than zero."))
            if rec.return_amount > rec.advance_id.advance_amount:
                raise UserError(_("Return amount cannot exceed the advance amount (%.2f).") % rec.advance_id.advance_amount)

    def action_po_confirm_return(self):
        """Process return from wizard"""
        self.ensure_one()
        advance = self.advance_id

        if advance.state != "post" or advance.advance_type != "purchase":
            raise UserError(_("Only posted purchase advances can be returned."))

        # Reverse journal entry (partial or full)
        if self.purchase_process == 'foreign_purchase':
            debit_or_credit_line_val =  self.return_amount * advance.local_currency
            reversal_move = self.env['account.move'].sudo().create({
                "ref": _("Return of %s") % advance.name,
                'date': fields.Date.context_today(self),
                'journal_id': advance.journal_id.id,
                'line_ids': [
                    (0, 0, {
                        'partner_id': advance.partner_id.id,
                        'account_id': advance.journal_id.default_account_id.id,
                        "name": _("Return of %s") % advance.name,
                        'debit': debit_or_credit_line_val,
                        'credit': 0.0,

                        'amount_currency': self.return_amount,
                        'currency_id': advance.currency_id.id if advance.currency_id else self.env.company.currency_id.id,
                    }),
                    (0, 0, {
                        'partner_id': advance.partner_id.id,
                        'account_id': advance.account_id.id,
                        "name": _("Return of %s") % advance.name,
                        'debit': 0.0,
                        'credit': debit_or_credit_line_val,

                        'amount_currency': -self.return_amount,
                        'currency_id': advance.currency_id.id if advance.currency_id else self.env.company.currency_id.id,
                    }),
                ],
            })
        else:
            reversal_move = self.env["account.move"].sudo().create({
            "ref": _("Return of %s") % advance.name,
            "date": fields.Date.context_today(self),
            "journal_id": advance.journal_id.id,
            "line_ids": [
                (0, 0, {
                    "partner_id": advance.partner_id.id,
                    "account_id": advance.journal_id.default_account_id.id,
                    "name": _("Return of %s") % advance.name,
                    "debit": self.return_amount,
                    "credit": 0.0,
                    'amount_currency': self.return_amount,
                }),
                (0, 0, {
                    "partner_id": advance.partner_id.id,
                    "account_id": advance.account_id.id,
                    "name": _("Return of %s") % advance.name,
                    "debit": 0.0,
                    "credit": self.return_amount,
                    'amount_currency': -self.return_amount,

                }),
            ],
        })
        reversal_move.action_post()
        advance.account_po_reverse_move_id = reversal_move.id


        # Create history entry -- SO Reverse entry history
        self.env["advance.adjustment.history"].create({
            "advance_id": advance.id,
            "adjustment_date": fields.Date.context_today(self),
            "adjustment_amount": -self.return_amount,
            "invoice_id": False,
            "sale_order_id": advance.sale_order_id.id,
        })

        # Update state if fully returned
        if self.return_amount == advance.advance_amount:
            advance.state = "adjusted"

        advance.note = (advance.note or "") + _("\nReturned %.2f on %s") % (self.return_amount, fields.Date.context_today(self))

        return {
            "name": _("Journal Entry"),
            "view_mode": "form",
            "res_model": "account.move",
            "type": "ir.actions.act_window",
            "res_id": reversal_move.id,
        }
