from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime


class ProcurementPlanLine(models.Model):
    _name = 'procurement.plan.line'

    _description = 'Procurement Plan Line'

    procurement_id = fields.Many2one(comodel_name='procurement.plan',
                                     string="Order Reference",
                                     required=True, ondelete='cascade', index=True, copy=False)
    product_id = fields.Many2one('product.product', string='Product', required=True)
    product_uom_qty = fields.Float(string='Quantity', required=True)
    price_unit = fields.Float(string='Unit Price', required=True)
    subtotal = fields.Float(string='Subtotal', compute='_compute_subtotal', store=True)
    uom_category_id = fields.Many2one(
        comodel_name='uom.category',
        string='UoM Category',
        related='product_id.uom_id.category_id',
        store=True,
        readonly=True
    )

    uom_id = fields.Many2one(
        comodel_name='uom.uom',
        string='Unit of Measure',
        required=True,  # Only show UoMs under the product's UoM category
    )

    @api.depends('product_uom_qty', 'price_unit')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.product_uom_qty * line.price_unit

    @api.onchange('product_id')
    def _onchange_product_id(self):
        """Update the UoM field based on the selected product."""
        for record in self:
            if record.product_id:
                record.uom_id = record.product_id.uom_id.id  # Set UoM to the product's UoM
                record.uom_category_id = record.product_id.uom_id.category_id  # Update UoM category
            else:
                record.uom_id = False
                record.uom_category_id = False


class ProcurementPlan(models.Model):
    _name = 'procurement.plan'
    _inherit = ['mail.thread']
    _description = 'Procurement Plan'
    _order = 'id desc'

    name = fields.Char(string='Reference', required=True, copy=False, readonly=True, tracking=True, default='/')
    initiator = fields.Many2one('res.users', string='Initiator', default=lambda self: self.env.user, auto_join=True,
                                readonly=True)
    fiscal_year = fields.Many2one('account.fiscal.year', string='Fiscal Year')
    date_from = fields.Date(string='Start Date', required=True, help='Start Date, included in the fiscal year.')
    date_to = fields.Date(string='End Date', required=True, help='End Date, included in the fiscal year.')
    state = fields.Selection([
        ('draft', "Draft"),
        ('approval_pending', "Approval Pending"),
        ('done', "Approved"),
        ('cancel', "Cancel"),
    ], default='draft', string="State", tracking=True, required=True, readonly=True)

    line_ids = fields.One2many(
        comodel_name='procurement.plan.line',
        inverse_name='procurement_id',
        string="Procurement Lines",
        copy=True, auto_join=True)

    plan_approval_history_ids = fields.One2many(
        comodel_name='proplan.approval.history',
        inverse_name='plan_id',
        string="Approval History",
        copy=True, auto_join=True)

    stage_id = fields.Many2one(
        "approval.line",
        "Approval Stage",
        copy=False,
        tracking=True,
        default=lambda self: self.env["approval.line"].search(
            [('config_id.approval_type', '=', 'pplan')],
            order="sequence asc",
            limit=1,
        ),
    )
    is_user_approver = fields.Boolean(
        string='Is User Approver',
        compute='_compute_is_user_approver'
    )

    @api.model
    def create(self, vals):
        requested_date = datetime.today().date()
        # Generate the sequence number
        new_seq = self.env['ir.sequence'].next_by_code('procurement.plan', requested_date) or '/'
        # Add your custom string to the sequence number
        custom_string = 'ProcurementPlan-'  # Example custom string
        vals['name'] = new_seq
        return super(ProcurementPlan, self).create(vals)

    def confirm(self):
        for record in self:
            if record.state == 'cancel':
                raise ValidationError("You cannot confirm Approval Data in 'cancel' stage")
            else:
                record.message_post(body="Confirm the requisition.")
                self.write({'state': 'approval_pending'})

    @api.depends('stage_id.user_ids')
    def _compute_is_user_approver(self):
        for rec in self:
            is_erp_manager = False
            has_approval_access = self.env.user in rec.stage_id.user_ids

            # Check if the current user is in the 'erp_manager' group
            erp_manager_group = self.env.ref('base.group_erp_manager')
            if erp_manager_group and self.env.user in erp_manager_group.users:
                is_erp_manager = True

            rec.is_user_approver = has_approval_access or is_erp_manager

    def action_approval_cancel(self):
        for records in self:
            if records.state == 'done':
                raise ValidationError("You cannot cancel Approval Data in 'Done' stage")
            records.state = 'cancel'

    def add_product_line(self):
        self.line_ids.create({
            'procurement_id': self.id,
            'product_id': False,  # Default value or required initial value
            'product_uom_qty': 0,
            'price_unit': 0,
        })

    @api.onchange('fiscal_year')
    def _onchange_fiscal_year(self):
        if self.fiscal_year:
            # Automatically set the date_from and date_to based on the selected fiscal_year
            self.date_from = self.fiscal_year.date_from
            self.date_to = self.fiscal_year.date_to

    @api.model
    def _default_product_id(self):
        return self.env['product.product'].search([], limit=1)

    def approve_plan(self):
        for record in self:
            # Validation: Check if there are any product lines in the requisition
            if not record.line_ids:
                raise ValidationError(
                    _("No products added to the  Account Invoice. Please add products to proceed."))

            # Validation: Check if the approval config exists
            approval_config = self.env["approval.config"].search([("approval_type", "=", 'pplan')], limit=1)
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
                'plan_id': record.id,
                'stage_id': record.stage_id.id,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now()
            }

            if next_stage and self.env.user in record.stage_id.user_ids:
                # Check if the next stage is the final stage
                final_stage = approval_config.approval_line_ids.filtered(lambda line: line.is_final())

                # If the next stage is the final stage, call `button_confirm` instead of just writing the state
                record.write({'stage_id': next_stage.id, 'state': 'approval_pending'})

                # if next_stage == final_stage:
                #     record.action_open_qc_wizard()  # Call the parent class method for final approval

                # Create the approval history record
                self.env['proplan.approval.history'].create(history_data)
            elif next_stage and self.env.user not in next_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")
            elif record.state == 'approval_pending':
                record.write({'state': 'done'})
                # Call the parent class's button_confirm method if there's no next stage and it's in draft state

                # Create the approval history record
                self.env['proplan.approval.history'].create(history_data)
            else:
                # If no next stage, raise an error (this should technically not happen)
                raise ValidationError(_("No Approval Remaining"))

    def send_back_note(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Send Back Note'),
            'res_model': 'sent.back.wizard.pplan',  # The wizard model name remains the same
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                # 'default_model_name': self._name,  # Pass the model name dynamically
                'pp_id': self.id,  # Pass the current record ID dynamically
            },
        }


class PurchaseGRNApproval(models.Model):
    _name = 'proplan.approval.history'
    _rec_name = 'plan_id'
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
    plan_id = fields.Many2one(
        comodel_name='procurement.plan',
        string="Plan ID",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False)
    note = fields.Text('Note', translate=True)


class ApprovalLine(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(selection_add=[('pplan', 'Procurement Plan')], ondelete={'pplan': 'set default'})
