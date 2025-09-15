from odoo import api, fields, models, _
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    is_producer_service = fields.Boolean(string='Producer Service Sale', default=False)

    def action_confirm(self):
        res = super(SaleOrder, self).action_confirm()
        for order in self:
            if order.is_producer_service:
                if order.picking_ids:
                    for picking in order.picking_ids:
                        try:
                            picking.sudo().button_validate()
                        except Exception as e:
                            raise UserError(_(
                                "Error while validating transfer %s for order %s:\n%s"
                            ) % (picking.name, order.name, str(e)))

                if all(picking.state == "done" for picking in order.picking_ids):
                    try:
                        invoice = order._create_invoices()
                        if invoice:
                            invoice.sudo().action_post()
                    except Exception as e:
                        raise UserError(_(
                            "Error while creating/posting invoice for order %s:\n%s"
                        ) % (order.name, str(e)))
                else:
                    raise UserError(_(
                        "Order %s cannot create invoice because some transfers are not in 'Done' stage!"
                    ) % (order.name))

        return res
