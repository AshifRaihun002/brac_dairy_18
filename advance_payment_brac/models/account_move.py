from odoo import models, fields, api, _
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = 'account.move'

    sale_advance_id = fields.Many2one('pasha.advance.management', string='Sale Advance Reference')
    sale_advance_ids = fields.Many2many(
        'pasha.advance.management',
        'account_move_sale_advance_rel',
        'move_id', 'advance_id',
        string='Sale Advance References'
    )
    sale_order_id = fields.Many2one('sale.order', string='Sales Order')

    purchase_advance_id = fields.Many2one('pasha.advance.management', string='Purchase Advance Reference')
    purchase_advance_ids = fields.Many2many(
        'pasha.advance.management',
        'account_move_purchase_advance_rel',
        'move_id', 'advance_id',
        string='Purchase Advance References'
    )
    purchase_order_id = fields.Many2one('purchase.order', string='Purchase Order Id')

    def button_adjust_advance(self):
        self.ensure_one()
        if not self.sale_advance_ids and self.move_type == 'out_invoice':
            raise UserError(_('No advance found for Sales!'))

        # elif not self.purchase_advance_ids and self.move_type == 'in_invoice':
        #     raise UserError(_('No advance found for Purchase!'))

        if self.move_type == 'out_invoice':

            return {
                'type': 'ir.actions.act_window',
                'name': 'Adjust Advance',
                'view_mode': 'form',
                'view_id': self.env.ref('advance_payment_brac.advance_adjustment_wizard').id,
                'res_model': 'advance.adjustment.wizard',
                'target': 'new',
                'context': {
                    'default_partner_id': self.partner_id.id,
                    # 'default_purchase_order_id': self.invoice_origin,
                    'default_sale_order_id': self.sale_order_id.id,
                    'default_move_type': self.move_type,
                },
            }

        elif self.move_type == 'in_invoice':

            return {
                'type': 'ir.actions.act_window',
                'name': 'Adjust Advance',
                'view_mode': 'form',
                'view_id': self.env.ref('advance_payment_brac.advance_adjustment_wizard').id,
                'res_model': 'advance.adjustment.wizard',
                'target': 'new',
                'context': {
                    'default_partner_id': self.partner_id.id,
                    'default_purchase_order_id': self.purchase_order_id.id,
                    'default_move_type': self.move_type,
                },
            }
