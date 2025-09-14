from typing import Dict, List

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PriceNegotiation(models.TransientModel):
    _name = 'price.negotiation'
    _description = "Price Negotiation"

    qo_id = fields.Many2one('cs.quotation.order', string='Quotation Order')
    qo_line_id = fields.Many2one('cs.quotation.order.vendor', string='Product')
    product_qty = fields.Float(string='Quantity', digits='Product Unit of Measure')
    unit_price = fields.Float(string='Unit Price')
    new_price = fields.Float(string='New Price')
    cs_status = fields.Selection(
        string='Comparative Statement Status',
        selection=[('draft', 'Draft'),('approval_pending', 'Approval Pending'), ('done', 'Done'), ('cancel', 'Cancelled')],
        # compute='_compute_cs_status',
        # store=False,
        readonly=False,
    )

    # @api.depends('qo_line_id')
    # def _compute_cs_status(self):
    #     """Compute the cs_status based on the selected qo_line_id."""
    #     for record in self:
    #         if record.qo_line_id:
    #             record.cs_status = record.qo_line_id.cs_status
    #         else:
    #             record.cs_status = False

    @api.model
    def create(self, vals):
        """ Create a sequence for the quotation model """
        qo_line_obj = self.env['cs.quotation.order.vendor'].search(
            [('id', '=', vals.get('qo_line_id')), ('cs_status', '!=', 'done')]
        )
        if qo_line_obj.cs_status == 'done':
            raise ValidationError(
                _("Cannot modify the price for the product '%s' as its comparative statement status is 'done'.")
                % qo_line_obj.product_id.display_name
            )
        price_history_obj = self.env['price.history'].sudo().create(
            {
                'qo_id': vals.get('qo_id'),
                'qo_line_id': vals.get('qo_line_id'),
                'user': self.env.user.id,
                'old_price': qo_line_obj.price_unit,
                'new_price': vals.get('new_price')
            }
        )

        qo_line_obj.price_unit = vals.get('new_price')
        qo_line_obj.price_subtotal = vals.get('new_price') * qo_line_obj.product_qty
        local_currency = qo_line_obj.cs_quotation_order_ids.local_currency or 0
        foreign_unit_price = vals.get('new_price', 0) / local_currency if local_currency != 0 and vals.get('new_price',
                                                                                                           0) else 0
        qo_line_obj.foreign_price_unit = foreign_unit_price
        qo_line_obj.foreign_price_subtotal = foreign_unit_price * qo_line_obj.product_qty

        return super(PriceNegotiation, self).create(vals)

    @api.onchange('qo_line_id')
    def onchange_product_qty(self):
        for line in self:
            line.product_qty = line.qo_line_id.product_qty
            line.unit_price = line.qo_line_id.price_unit
            line.cs_status = line.qo_line_id.cs_status


class PriceHistory(models.Model):
    _name = 'price.history'
    _description = 'Price History'

    qo_id = fields.Many2one('cs.quotation.order', string='Quotation Order')
    qo_line_id = fields.Many2one('cs.quotation.order.vendor', string='Quotation Order Line')
    user = fields.Many2one('res.users', string='User')
    old_price = fields.Float(string='Old Price')
    new_price = fields.Float(string='New Price')
