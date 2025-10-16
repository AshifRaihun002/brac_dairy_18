from odoo import models, fields, api, _


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    account_move_id = fields.Many2one('account.move', string='Bill')
    purchase_order_id = fields.Many2one('purchase.order', string='Purchase Order')

    @api.onchange('account_move_id')
    def _onchange_account_move_id(self):
        for rec in self:
            if rec.account_move_id:
                rec.amount = rec.account_move_id.amount_residual
            else:
                rec.amount = 0


