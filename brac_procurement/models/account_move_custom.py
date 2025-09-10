from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
from datetime import datetime


class AccountInvoiceCustom(models.Model):
    _inherit = 'account.move'
    # _description = 'Account Move Modification For Brac'

    invoice_approval_history_ids = fields.One2many(
        comodel_name='invoice.approval.history',
        inverse_name='invoice_id',
        string="Approval History",
        copy=True, auto_join=True)

    approval_config_id = fields.Many2one(
        'approval.config',
        string='Approval TOA',
        domain="[('approval_type', '=', 'invoice')]"
    )

    stage_id = fields.Many2one(
        "approval.line",
        "Approval Stage",
        copy=False,
        tracking=True,
        domain="[('config_id', '=', approval_config_id), ('config_id', '!=', False)]"
    )
    is_user_approver = fields.Boolean(
        string='Is User Approver',
        compute='_compute_is_user_approver'
    )
    custom_conversion_rate = fields.Float(string="Conversion Rate", default=1.0)

    picking_ids = fields.Many2many('stock.picking', string='Pickings')

    pic_count = fields.Integer(
        string="Picking Count", compute="_compute_picking_count", store=True
    )

    @api.depends('picking_ids')
    def _compute_picking_count(self):
        for order in self:
            order.pic_count = len(order.picking_ids)

    # @api.depends('custom_conversion_rate', 'invoice_line_ids.price_unit', 'invoice_line_ids.quantity')
    # def _recompute_dynamic_lines(self, recompute_tax_base_amount=False):
    #     """
    #     Override the dynamic line recomputation to use custom_conversion_rate for price calculations.
    #     """
    #     for move in self:
    #         if move.custom_conversion_rate > 0:
    #             for line in move.invoice_line_ids:
    #                 if line.purchase_line_id:
    #                     # Apply the custom conversion rate
    #                     line.price_unit = line.purchase_line_id.price_unit * move.custom_conversion_rate
    #         # Proceed with other computations as per Odoo's standard behavior
    #         super(AccountInvoiceCustom, move)._recompute_dynamic_lines(recompute_tax_base_amount=recompute_tax_base_amount)

    @api.onchange('approval_config_id')
    def onchange_approval_config_id(self):
        for rec in self:
            if rec.approval_config_id:
                rec.stage_id = self.env["approval.line"].search([('config_id', '=', rec.approval_config_id.id)],
                                                                limit=1).id

    @api.depends('custom_conversion_rate', 'line_ids.price_unit', 'line_ids.debit', 'line_ids.credit')
    def _recompute_dynamic_lines(self, recompute_tax_base_amount=False):
        """
        Override dynamic line recomputation to use custom conversion rate.
        """
        for move in self:
            if move.custom_conversion_rate > 0:
                for line in move.line_ids:
                    # Apply the custom conversion rate to debit and credit values
                    if line.debit > 0:
                        line.debit = line.debit * move.custom_conversion_rate
                    if line.credit > 0:
                        line.credit = line.credit * move.custom_conversion_rate

                    # Update the price_unit if applicable
                    if line.price_unit > 0:
                        line.price_unit = line.price_unit * move.custom_conversion_rate

        # Call the base implementation for taxes and other computations
        super(AccountInvoiceCustom, self)._recompute_dynamic_lines(recompute_tax_base_amount=recompute_tax_base_amount)

    @api.depends('stage_id.user_ids')
    def _compute_is_user_approver(self):
        for rec in self:
            is_erp_manager = False
            has_approval_access = self.env.user in rec.stage_id.user_ids

            # Check if the current user is in the 'erp_manager' group
            # erp_manager_group = self.env.ref('base.group_erp_manager')
            # if erp_manager_group and self.env.user in erp_manager_group.users:
            #     is_erp_manager = True

            rec.is_user_approver = has_approval_access

    def action_view_pickings(self):
        """Return an action to view the pickings linked to this invoice."""
        self.ensure_one()
        action = {
            'type': 'ir.actions.act_window',
            'name': 'Related Pickings',
            'view_mode': 'list,form',
            'res_model': 'stock.picking',
            'domain': [('id', 'in', self.picking_ids.ids)],
            'context': self._context,
        }
        return action

    def approve_invoice(self):
        for record in self:
            # Validation: Check if there are any product lines in the invoice
            if not record.invoice_line_ids:
                raise ValidationError(
                    _("No products added to the Account Invoice. Please add products to proceed.")
                )

            if record.move_type == 'in_invoice' and not record.invoice_date:
                raise ValidationError(
                    _("Please Select the Bill Date!")
                )

            if record.move_type == 'in_invoice' and record.invoice_line_ids:
                for line in record.invoice_line_ids:
                    if line.account_id.account_type == 'asset_fixed':
                        if not line.asset_user_id or not line.asset_location_id:
                            raise ValidationError(
                                _("Please Select Asset Location and Asset User!")
                            )

            # Validation: Check if the approval config exists
            approval_config = record.approval_config_id
            if not approval_config:
                raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))

            # Current stage sequence
            current_stage_sequence = record.stage_id.sequence

            # Find the next stage based on the current stage's sequence
            next_stage = self.env['approval.line'].sudo().search(
                [
                    ('config_id', '=', approval_config.id),
                    ('sequence', '>', current_stage_sequence),
                ],
                order='sequence asc',  # Ascending order to get the immediate next stage
                limit=1
            )

            # Prepare history data for logging approval actions
            history_data = {
                'action_type': 'authorized',
                'invoice_id': record.id,
                'stage_id': record.stage_id.id,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now()
            }

            if next_stage:
                # Move to the next stage
                record.write({'stage_id': next_stage.id, 'state': 'draft'})
                self.env['invoice.approval.history'].create(history_data)

                # Check if the next stage is configured to send an email
            else:
                # If no next stage, check if it's the final stage
                final_stage = approval_config.approval_line_ids.filtered(lambda line: line.is_final())
                if record.stage_id == final_stage:
                    # Final stage: Confirm the invoice
                    record.action_post()
                    record.write({'state': 'posted'})  # Ensure state is updated correctly
                    self.env['invoice.approval.history'].create(history_data)
                else:
                    raise ValidationError(
                        _("No next stage found, but this is not marked as the final stage. Please check the approval configuration."))

    def send_back_note(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Send Back Note'),
            'res_model': 'sent.back.wizard.invoice',  # The wizard model name remains the same
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                # 'default_model_name': self._name,  # Pass the model name dynamically
                'invoice_id': self.id,  # Pass the current record ID dynamically
            },
        }


class PurchaseinvoiceApproval(models.Model):
    _name = 'invoice.approval.history'
    _rec_name = 'invoice_id'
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
    invoice_id = fields.Many2one(
        comodel_name='account.move',
        string="Invoice ID",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False)
    note = fields.Text('Note', translate=True)


class ApprovalLine(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(selection_add=[('invoice', 'Bill')], ondelete={'invoice': 'set default'})


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    @api.depends('currency_id', 'company_id', 'move_id.date')
    def _compute_currency_rate(self):
        super()._compute_currency_rate()

        for line in self:
            #[TODO]
            if line.purchase_order_id and line.purchase_order_id.local_currency>0:
                line.currency_rate = 1/line.purchase_order_id.local_currency
                # if line.currency_id:
                #     # line.currency_rate = self.env['res.currency']._get_conversion_rate(
                #     #     from_currency=line.company_currency_id,
                #     #     to_currency=line.currency_id,
                #     #     company=line.company_id,
                #     #     date=line.move_id.invoice_date or line.move_id.date or fields.Date.context_today(line),
                #     # )
                #     line.currency_rate =
                # else:
                #     line.currency_rate = 1
