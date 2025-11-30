from odoo import api, fields, models, _
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = 'account.move'

    advance_to_third_party_id = fields.Many2one(
        'advance.third.party',
        string="Advance",
        help="Related Advance Third Party record."
    )

    purchase_journal_entry_id = fields.Many2one('account.move', string='Purchase Journal Entry')
    inter_company_fund_transfer_id = fields.Many2one('inter.company.fund.transfer', string='Inter Company Fund Transfer')

    def action_post(self):
        res = super().action_post()
        for move in self:
            if move.move_type == 'in_invoice':
                if not move.purchase_journal_entry_id:
                    po_related_line = move.invoice_line_ids.filtered(
                        lambda l: (
                                (l.purchase_line_id or l.purchase_order_id)
                                and l.product_id
                                and l.product_id.type == "consu"
                                and l.product_id.categ_id.property_valuation == "real_time"
                                and l.product_id.categ_id.property_cost_method == "average"
                        )
                    )
                    if po_related_line:
                        partner = move.partner_id

                        move_lines_vals = []
                        total_amount = 0.0

                        for line in po_related_line:
                            accounts_data = line.product_id.product_tmpl_id.get_product_accounts()
                            stock_input_acc = accounts_data.get('stock_input')
                            if not stock_input_acc:
                                raise UserError(
                                    _("No stock incoming account defined on product %s") % line.product_id.display_name)

                            line_amount = line.price_subtotal or line.debit or line.credit
                            total_amount += line_amount

                            move_lines_vals.append((0, 0, {
                                'name': _('Stock Incoming for %s') % line.product_id.display_name,
                                'account_id': stock_input_acc.id,
                                'credit': line_amount,
                                'debit': 0.0,
                                'partner_id': partner.id,
                                'product_id': line.product_id.id,
                            }))

                            move_lines_vals.append((0, 0, {
                                'name': _('Product Category Input Account'),
                                'account_id': line.product_id.categ_id.input_categ_account_id.id,
                                'debit': line_amount,
                                'credit': 0.0,
                                'partner_id': partner.id,
                            }))

                        journal = move.journal_id
                        if not journal:
                            raise UserError(_("No journal found for the Bill %s") % move.name)

                        extra_move = self.env['account.move'].sudo().create({
                            'journal_id': journal.id,
                            'date': move.date,
                            'ref': _('Extra Journal Entry for %s') % move.name,
                            'line_ids': move_lines_vals,
                        })

                        move.purchase_journal_entry_id = extra_move.id
                        extra_move.sudo().action_post()

                if move.purchase_journal_entry_id and move.purchase_journal_entry_id.state == 'draft':
                    move.purchase_journal_entry_id.sudo().action_post()

        return res


    def button_draft(self):
        res = super().button_draft()
        for move in self:
            if move.purchase_journal_entry_id:
                move.purchase_journal_entry_id.sudo().button_draft()
                move.purchase_journal_entry_id.sudo().unlink()
                move.purchase_journal_entry_id = False
        return res

    def action_register_payment(self):
        result = super().action_register_payment()

        result['context']['default_account_move_id'] = self.id if self.id else False

        return result
