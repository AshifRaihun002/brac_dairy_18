from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
from datetime import datetime


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    qc_history_ids = fields.One2many('stock.picking.qc.product.history',
                                     'picking_id',
                                     string='QC Product Lines',)
    is_qc_process = fields.Boolean(string="QC Processed", default=False, readonly=False, tracking=True)
    qc_state = fields.Selection(
        [
            ('store_confirm', 'Store Confirmation Pending'),
            ('qc_pending', 'QC Pending'),
            ('qc_done', 'QC Done')
        ], string="Receive status State", default='store_confirm'
    )
    invoice_created = fields.Boolean(string="Invoice Created", default=False)

    # @api.depends('check_ids', 'check_ids.quality_state', 'check_ids.qty_line')
    # def _compute_qc_history_ids(self):
    #     for picking in self:
    #         lines = []
    #         # gather fail qty per product from quality.check (lowest or sum)
    #         fail_by_product = {}
    #         for qc in picking.check_ids:
    #             if qc.product_id:
    #                 # here you can implement your "lowest" or "sum" rule
    #                 fail_by_product.setdefault(qc.product_id.id, []).append(qc)
    #
    #         # build history records (not written to DB, just for view)
    #         for product_id, qcs in fail_by_product.items():
    #             # for demo: take min fail qty = 1 per check; adjust as per your model
    #             fail_qty = len([q for q in qcs if q.quality_state == 'fail'])
    #             # get picking qty for that product
    #             picking_qty = sum(picking.move_ids_without_package.filtered(
    #                 lambda m: m.product_id.id == product_id).mapped('quantity'))
    #             pass_qty = picking_qty - fail_qty
    #
    #             lines.append((0, 0, {
    #                 'product_id': product_id,
    #                 'fail_quantity': fail_qty,
    #                 'pass_quantity': pass_qty,
    #                 'hold_quantity': 0.0,
    #             }))
    #
    #         # picking.qc_history_ids = lines
    #         picking.write({'qc_history_ids': lines})

    @api.onchange('is_qc_process')
    def _onchange_is_qc_process(self):
        """Set product_uom_qty to quantity if is_qc_process is True."""
        if self.is_qc_process:
            self.product_uom_qty = self.quantity

    def store_confirm(self):
        for record in self:
            # Validation: Check if there are any product lines in the requisition
            if not record.move_ids:
                raise ValidationError(
                    _("No products added to the Single Source Selection. Please add products to proceed."))
            else:
                self.qc_state = 'qc_pending'


class StockPickingQCProductLine(models.Model):
    _name = 'stock.picking.qc.product.history'
    _description = 'Stock Picking QC Product Line'

    picking_id = fields.Many2one('stock.picking', string='Picking', required=True)
    product_id = fields.Many2one('product.product', string='Product', required=True)
    pass_quantity = fields.Float(string="Pass Quantity")
    fail_quantity = fields.Float(string="Fail Quantity")
    hold_quantity = fields.Float(string="Hold Quantity")


class ReturnPicking(models.TransientModel):
    _inherit = 'stock.return.picking'

    def create_returns(self):
        res = super().create_returns()
        stock_picking_obj = self.env[self.env.context.get('active_model')].browse(self.env.context.get('active_id'))
        stock_move_ids = stock_picking_obj.move_ids
        return_move_ids = self.product_return_moves

        for stock_move in stock_move_ids:
            items = return_move_ids.filtered(
                lambda self: self.product_id == stock_move.product_id and
                             self.quantity > stock_move.product_uom_qty
                             and stock_move.picking_code == 'incoming'
            )
            if items:
                raise ValidationError("You don't enter more than demand quantity.")
        return res