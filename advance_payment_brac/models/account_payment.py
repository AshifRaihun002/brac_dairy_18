from odoo import models, fields, api, _


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    purchase_order_id = fields.Many2one('purchase.order', string='Purchase Order')
    is_advance = fields.Boolean(string='Is Advance?', default=False)

    @api.onchange('purchase_order_id')
    def _onchange_purchase_order_id(self):
        for rec in self:
            if not rec.is_advance and rec.purchase_order_id:
                rec.amount = rec.purchase_order_id.advance_amount
            elif rec.is_advance and rec.purchase_order_id:
                rec.amount = rec.purchase_order_id.advance_amount
            else:
                rec.amount = rec.amount
