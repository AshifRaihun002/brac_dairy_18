from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
from datetime import datetime


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    pass_quantity = fields.Float(string="Total Pass Quantity", store=True)
    fail_quantity = fields.Float(string="Total Fail Quantity", store=True)
    hold_quantity = fields.Float(string="Total Hold Quantity", store=True)
    qc_product_line_ids = fields.One2many('stock.picking.qc.product.line', 'picking_id', string='QC Product Lines')
    is_qc_process = fields.Boolean(string="QC Processed", default=False, readonly=False, tracking=True)

    grn_approval_history_ids = fields.One2many(
        comodel_name='grn.approval.history',
        inverse_name='picking_id',
        string="Approval History",
        copy=True, auto_join=True)

    stage_id = fields.Many2one(
        "approval.line",
        "Approval Stage",
        copy=False,
        tracking=True,
        default=lambda self: self.env["approval.line"].search(
            [('config_id.approval_type', '=', 'grn')],
            order="sequence asc",
            limit=1,
        ),
    )
    qc_state = fields.Selection([
        ('store_confirm', 'Store Confirm'),
        ('qc_pending', 'QC Pending'),
        ('qc_passed', 'QC Passed'),
        ('qc_partial', 'QC Partial'),
        ('qc_failed', 'QC Failed'),
    ], string="Receive status State", default='store_confirm', store=True)

    invoice_created = fields.Boolean(string="Invoice Created", default=False)

    @api.onchange('is_qc_process')
    def _onchange_is_qc_process(self):
        """Set product_uom_qty to quantity if is_qc_process is True."""
        if self.is_qc_process:
            self.product_uom_qty = self.quantity

    def approve_grn(self):
        for record in self:
            # Validation: Check if there are any product lines in the requisition
            if not record.move_ids:
                raise ValidationError(
                    _("No products added to the  Account Invoice. Please add products to proceed."))

            # Validation: Check if the approval config exists
            approval_config = self.env["approval.config"].search([("approval_type", "=", 'grn')], limit=1)
            if not approval_config:
                raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))

            current_stage_sequence = record.stage_id.sequence

            # Find the next stage based on the current stage's sequence
            next_stage = self.env['approval.line'].sudo().search(
                [
                    ('config_id', '=', approval_config.id),
                    ('sequence', '>', current_stage_sequence),
                ],
                order='sequence asc',  # Ensure it's ascending to get the immediate next stage
                limit=1
            )

            # Prepare history data
            history_data = {
                'action_type': 'authorized',
                'picking_id': record.id,
                'stage_id': record.stage_id.id,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now()
            }

            if next_stage and self.env.user in next_stage.user_ids:
                # Check if the next stage is the final stage
                final_stage = approval_config.approval_line_ids.filtered(lambda line: line.is_final())

                # If the next stage is the final stage, call `button_confirm` instead of just writing the state
                record.write({'stage_id': next_stage.id})
                record.move_ids.state = 'assigned'
                # if next_stage == final_stage:
                #     record.action_open_qc_wizard()  # Call the parent class method for final approval

                # Create the approval history record
                self.env['grn.approval.history'].create(history_data)
            elif next_stage and self.env.user not in next_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")
            elif record.state == 'assigned':
                # Call the parent class's button_confirm method if there's no next stage and it's in draft state
                record.action_open_qc_wizard()

                # Create the approval history record
                self.env['grn.approval.history'].create(history_data)
            else:
                # If no next stage, raise an error (this should technically not happen)
                raise ValidationError(_("No Approval Remaining"))

    def action_open_qc_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Quality Control Wizard',
            'res_model': 'stock.picking.qc.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('brac_procurement.view_stock_picking_qc_wizard_form').id,
            'target': 'new',
            'context': {'default_picking_id': self.id}
        }

    def stoer_confirm(self):
        for record in self:
            # Validation: Check if there are any product lines in the requisition
            if not record.move_ids:
                raise ValidationError(
                    _("No products added to the Single Source Selection. Please add products to proceed."))
            else:
                self.qc_state = 'qc_pending'


class PurchaseGRNApproval(models.Model):
    _name = 'grn.approval.history'
    _rec_name = 'picking_id'
    _description = 'Approval History'

    date = fields.Datetime('Date', default=fields.Datetime.now)
    stage_id = fields.Many2one('approval.line', string='Approval Stage')
    user_id = fields.Many2one('res.users', 'Action Taken By', default=lambda self: self.env.user)
    action_type = fields.Selection(
        [
            ('authorized', 'Authorized'),
            ('sent_back', 'Sent Back'),
            ('review', 'Review')
        ],
        required=True
    )
    picking_id = fields.Many2one(
        comodel_name='stock.picking',
        string="Picking ID",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False)
    note = fields.Text('Note', translate=True)


class ApprovalLine(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(selection_add=[('grn', 'GRN')], ondelete={'grn': 'set default'})


class StockPickingQCProductLine(models.Model):
    _name = 'stock.picking.qc.product.line'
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