from odoo import api, fields, models, _
from odoo.exceptions import UserError


class ResStockReturnPickingLine(models.TransientModel):
    _inherit = 'stock.return.picking.line'

    @api.onchange('quantity')
    def _onchange_move_quantity(self):
        if self.quantity > self.move_quantity:
            raise UserError(_("You can not return more than the quantity of the product."))
