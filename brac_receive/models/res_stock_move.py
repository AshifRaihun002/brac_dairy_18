from odoo import models, fields, api
from odoo.exceptions import ValidationError


class StockMove(models.Model):
    _inherit = 'stock.move'

    # dc_qty = fields.Float(string='DC Qty')
    # received_qty = fields.Float(string="Received Qty", default=0.0)
    # po_qty = fields.Float(string="PO Qty", compute="_compute_purchase_line_po_qty")
    # fail_qty = fields.Float(string="Fail Qty", compute="_compute_fail_qty")
    # unit_rate = fields.Float(string='Unit Rate', compute="_compute_purchase_line_unit_rate")
    # comment = fields.Char(string='Comment', default='')
    #
    #
    # def _compute_quantity(self):
    #     """Quantity can't more than Receipt qty"""
    #     for rec in self:
    #         if rec.received_qty and rec.quantity > rec.received_qty and rec.picking_id.picking_type_code != 'incoming':
    #             raise ValidationError("Quantity can't more than Receipt qty")
    #     return super(StockMove, self)._compute_quantity()
    #
    # @api.depends('product_qty')
    # def _compute_dc_qty(self):
    #     for rec in self:
    #         rec.dc_qty = rec.product_qty
    #
    # @api.depends('received_qty', 'quantity')
    # def _compute_fail_qty(self):
    #     for rec in self:
    #         rec.fail_qty = rec.received_qty - rec.quantity
    #
    # @api.depends('purchase_line_id')
    # def _compute_purchase_line_unit_rate(self):
    #     for rec in self:
    #         rec.unit_rate = rec.purchase_line_id.price_unit or 0.0
    #
    # @api.depends('purchase_line_id')
    # def _compute_purchase_line_po_qty(self):
    #     for rec in self:
    #         rec.po_qty = rec.purchase_line_id.product_qty or 0.0
