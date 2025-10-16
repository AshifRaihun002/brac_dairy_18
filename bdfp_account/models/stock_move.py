from odoo import models, fields, api, _
from odoo.exceptions import UserError


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _get_src_account(self, accounts_data):
        """ Returns the payable account of the vendor if the move is a purchase move --> Farhan """
        self.ensure_one()
        if self.purchase_line_id and self.product_id.type == "consu" and self.product_id.categ_id.property_valuation == "real_time" and self.product_id.categ_id.property_cost_method == "average":
            if not self.product_id.categ_id.input_categ_account_id:
                raise UserError(_("Product Category doesn't have a input account configured. Please configure a input account for the product category '%s'.") % self.product_id.categ_id.name)
            return self.product_id.categ_id.input_categ_account_id.id

        return super()._get_src_account(accounts_data)
