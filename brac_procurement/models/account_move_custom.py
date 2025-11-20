from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
from datetime import datetime, timedelta


class ResAccountMove(models.Model):
    _inherit = 'account.move'

    invoice_approval_history_ids = fields.One2many(comodel_name='invoice.approval.history', inverse_name='invoice_id', string="Approval History", copy=True, auto_join=True)
    approval_config_id = fields.Many2one('approval.config', string='Approval TOA', domain="[('approval_type', '=', 'invoice')]")
    stage_id = fields.Many2one(
        "approval.line", "Approval Stage", copy=False, tracking=True,
        domain="[('config_id', '=', approval_config_id), ('config_id', '!=', False)]"
    )
    is_user_approver = fields.Boolean(string='Is User Approver', compute='_compute_is_user_approver')
    custom_conversion_rate = fields.Float(string="Conversion Rate", default=1.0)
    picking_ids = fields.Many2many('stock.picking', string='Pickings')
    pic_count = fields.Integer(string="Picking Count", compute="_compute_picking_count", store=True)
    concern_dept = fields.Many2one('hr.department', string='Concern Department', readonly=False,
                                   domain="[('is_procurement', '=', True)]")

    @api.depends('picking_ids')
    def _compute_picking_count(self):
        for order in self:
            order.pic_count = len(order.picking_ids)

    @api.onchange('approval_config_id')
    def onchange_approval_config_id(self):
        for rec in self:
            if rec.approval_config_id:
                rec.stage_id = self.env["approval.line"].search([('config_id', '=', rec.approval_config_id.id)],
                                                                limit=1).id

    @api.depends('needed_terms', 'invoice_date')
    def _compute_invoice_date_due(self):
        today = fields.Date.context_today(self)

        for move in self:

            if move.needed_terms:
                # Reproduce original Odoo logic (without calling super)
                move.invoice_date_due = max(
                    (line['date_maturity'] for line in move.needed_terms.keys() if line),
                    default=today,
                )
                continue

            if move.invoice_date:
                # Auto add 30 days
                move.invoice_date_due = move.invoice_date + timedelta(days=30)
                continue

            move.invoice_date_due = today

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
        super(ResAccountMove, self)._recompute_dynamic_lines(recompute_tax_base_amount=recompute_tax_base_amount)

    @api.depends('stage_id.user_ids')
    def _compute_is_user_approver(self):
        for rec in self:
            is_erp_manager = False
            has_approval_access = self.env.user in rec.stage_id.user_ids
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


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    @api.depends('currency_id', 'company_id', 'move_id.date')
    def _compute_currency_rate(self):
        super()._compute_currency_rate()

        for line in self:
            #[TODO]
            if line.purchase_order_id and line.purchase_order_id.local_currency>0:
                line.currency_rate = 1/line.purchase_order_id.local_currency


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

