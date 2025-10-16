from odoo import models, fields, api, _


class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    account_move_id = fields.Many2one('account.move', string='Bill', readonly=True)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)

        account_move_id = self.env.context.get('default_account_move_id')
        if account_move_id:
            res.update({
                'account_move_id': account_move_id
            })

        return res

    def _create_payment_vals_from_wizard(self, batch_result):
        payment_vals = super(AccountPaymentRegister, self)._create_payment_vals_from_wizard(batch_result)

        account_move_id = self.account_move_id.id if self.account_move_id else False
        if account_move_id:
            payment_vals.update({
                'account_move_id': account_move_id
            })

        return payment_vals
