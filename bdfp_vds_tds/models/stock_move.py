from odoo import models, fields, api


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _get_in_svl_vals(self, forced_quantity):
        svl_vals_list = super(StockMove, self)._get_in_svl_vals(forced_quantity)
        for svl in svl_vals_list:
            stock_move = self.env['stock.move'].browse(svl['stock_move_id'])
            if stock_move.purchase_line_id and stock_move.purchase_line_id.vat_and_ait == 'excluding_vat_tax':
                if stock_move.purchase_line_id.rebate_applicable:
                    svl['unit_cost'] = (stock_move.purchase_line_id.price_total - stock_move.purchase_line_id.price_tax) / svl['quantity']

                else:
                    svl['unit_cost'] = stock_move.purchase_line_id.price_total / svl['quantity']
        return svl_vals_list