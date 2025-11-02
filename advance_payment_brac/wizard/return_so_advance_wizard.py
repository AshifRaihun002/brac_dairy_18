from odoo import models, fields, api, _
from odoo.exceptions import UserError


class AdvanceReturnWizard(models.TransientModel):
    _name = "advance.return.wizard"
    _description = "Return Sale Advance"

    advance_id = fields.Many2one("pasha.advance.management", string="Advance Reference", required=True, readonly=True)
    return_amount = fields.Float(string="Return Amount", required=True)
    advance_type = fields.Selection([
        ('sales', 'Sales'),
        ('purchase', 'Purchase'),
    ], string='Advance Type')

    @api.constrains("return_amount")
    def _check_return_amount(self):
        for rec in self:
            if rec.return_amount <= 0:
                raise UserError(_("Return amount must be greater than zero."))
            if rec.return_amount > rec.advance_id.advance_amount:
                raise UserError(_("Return amount cannot exceed the advance amount (%.2f).") % rec.advance_id.advance_amount)

    def action_confirm_return(self):
        """Process return from wizard"""
        self.ensure_one()
        advance = self.advance_id

        if advance.state != "post" or advance.advance_type != "sales":
            raise UserError(_("Only posted sales advances can be returned."))

        # Reverse journal entry (partial or full)
        reversal_move = self.env["account.move"].sudo().create({
            "ref": _("Return of %s") % advance.name,
            "date": fields.Date.context_today(self),
            "journal_id": advance.journal_id.id,
            "line_ids": [
                (0, 0, {
                    "partner_id": advance.partner_id.id,
                    "account_id": advance.journal_id.default_account_id.id,
                    "name": _("Return of %s") % advance.name,
                    "debit": 0.0,
                    "credit": self.return_amount,
                }),
                (0, 0, {
                    "partner_id": advance.partner_id.id,
                    "account_id": advance.account_id.id,
                    "name": _("Return of %s") % advance.name,
                    "debit": self.return_amount,
                    "credit": 0.0,
                }),
            ],
        })
        reversal_move.action_post()
        advance.account_reverse_move_id = reversal_move.id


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
