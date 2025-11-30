from odoo import models, fields, api, _
from odoo.exceptions import UserError


class ModelFarmer(models.Model):
    _name = "model.farmer"
    _description = "Model Farmer Application"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"
    _rec_name = 'farmer_id'

    name = fields.Char(
        string="Reference",
        required=True,
        copy=False,
        readonly=True,
        default="New"
    )

    farmer_id = fields.Many2one(
        "res.partner",
        string="Farmer",
        required=True,
        domain="[('is_farmer', '=', True), ('active_status', '=', 'active'), ('is_model_farmer', '=', False), ('company_id', '=', company_id)]",
        tracking=True
    )
    farmer_code = fields.Char(string="System Code", related='farmer_id.producer_code', store=True, readonly=True)

    company_id = fields.Many2one(
        "res.company",
        string="Chilling Center",
        default=lambda self: self.env.company.id
    )
    company_id_code = fields.Char(string="Chilling Center Code", related='company_id.cc_code', store=True, readonly=True)

    mobile_number = fields.Char(string="Mobile Number", related='farmer_id.mobile', store=True, readonly=True)

    # Farm Details
    farmers_name = fields.Char(string="Farmer's Name", related="farmer_id.name", store=True)
    code_no = fields.Char(string="Code No", tracking=True)
    address = fields.Text(string="Address")
    total_cattle = fields.Integer(string="Total Cattle", related='farmer_id.total_cows', store=True, readonly=True)
    milking_cow = fields.Char(string="Milking Cow", related='farmer_id.present_milking_cow', store=True, readonly=True)
    heifer = fields.Integer(string="Heifer", related='farmer_id.heifer', store=True, readonly=True)
    calf = fields.Integer(string="Calf", related='farmer_id.calf', store=True, readonly=True)

    # Model Farm Criteria Fields with Selection (Done/Not Done)
    good_housing_practice = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Good Housing Practice", tracking=True)

    feed_trough_farm = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Feed Trough (farm)", tracking=True)

    production_card_keeping = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Production Card Keeping", tracking=True)

    health_card_keeping = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Health Card Keeping", tracking=True)

    ear_tagging_cow = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Ear Tagging (Cow)", tracking=True)

    concentrate_feeding = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Concentrate Feeding", tracking=True)

    bucket_feeding_calf = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Bucket Feeding for Calf", tracking=True)

    separate_calf_pen = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Separate Calf Pen", tracking=True)

    tree_water_access = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Free Water Access", required=True, tracking=True)

    un_tie_up = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Untie Up", required=True, tracking=True)

    fodder_cultivation = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Fodder Cultivation (Dec)", tracking=True)

    silage_making = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Silage Making (kg)", tracking=True)

    vaccination = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Vaccination", tracking=True)

    de_worming = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Deworming", tracking=True)

    bio_gas = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Bio Gas", tracking=True)

    artificial_insemination = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Artificial Insemination", tracking=True)

    record_keeping = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Record Keeping", tracking=True)

    farm_management_training = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Farm Management Training", tracking=True)

    aluminum_can_milk = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Use of Aluminum Can for Milk Carrying", tracking=True)

    mastitis_management = fields.Selection([
        ('done', 'Done'),
        ('not_done', 'Not Done')
    ], string="Mastitis Management Program", tracking=True)

    remarks = fields.Text(string="Remarks", tracking=True)

    # Status and Approval
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('submit_for_approval', 'Submitted for Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('cancel', 'Cancelled'),
    ], string="Status", default='draft', required=True, tracking=True, copy=False)

    is_approved = fields.Boolean(string="Is Approved", default=False)

    approval_stage_id = fields.Many2one(
        'approval.line',
        string="Approval Stage",
        compute="_compute_approval_stage",
        store=True,
        readonly=True,
        help="Current approval stage."
    )

    model_farmer_approval_history_line_ids = fields.One2many(
        'producer.approval.history',
        'model_farmer_id',
        string="Model Farmer Approval History",
    )

    date = fields.Date(string="Application Date", default=fields.Date.context_today, tracking=True)

    update_model_farmer_info = fields.Boolean(string="Update Model Farmer Info", default=False, compute="_compute_update_model_farmer_info")

    @api.depends_context('uid')
    @api.depends('state')
    def _compute_update_model_farmer_info(self):
        for record in self:
                record.update_model_farmer_info = self.env.user.has_group(
                "producer_management.group_update_model_farmer_application_info") and record.state != 'draft'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code("model.farmer.seq") or "New"
        return super().create(vals_list)

    @api.depends('company_id')
    def _compute_approval_stage(self):
        for rec in self:
            if rec.company_id:
                approval = self.env['approval.line'].sudo().search(
                    [
                        ('approval_type', '=', 'model_farmer')
                    ],
                    order="sequence asc",
                    limit=1,
                )
                rec.approval_stage_id = approval
            else:
                rec.approval_stage_id = False

    @api.onchange('farmer_id')
    def _onchange_farmer_id(self):
        if self.farmer_id:
            self.farmers_name = self.farmer_id.name
            self.address = self.farmer_id.contact_address

    def action_confirm(self):
        for rec in self:
            if rec.state == 'draft':
                # Validate mandatory criteria before confirming
                if rec.tree_water_access != 'done':
                    raise UserError("9. Free water access must be marked as 'Done' before confirming.")
                if rec.un_tie_up != 'done':
                    raise UserError("10. Un tie up must be marked as 'Done' before confirming.")
                rec.state = 'confirmed'
            else:
                raise UserError("Only draft records can be confirmed.")

    def action_submit_for_approval(self):
        """Submit the application for approval workflow"""
        for rec in self:
            if rec.state == 'confirmed':
                # Initialize approval stage when submitting
                if not rec.approval_stage_id:
                    rec._compute_approval_stage()

                # Always move to submit_for_approval state
                rec.state = 'submit_for_approval'
            else:
                raise UserError("Only confirmed records can be submitted for approval.")

    def action_set_to_draft(self):
        for rec in self:
            if rec.state in ['cancel', 'rejected']:
                rec.state = 'draft'
                rec.approval_stage_id = rec._compute_approval_stage()
                rec.is_approved = False
                # Clear rejection reason from remarks if it was rejected
                if 'Rejection Reason:' in (rec.remarks or ''):
                    rec.remarks = rec.remarks.split('\n\nRejection Reason:')[0] if rec.remarks else ''
            else:
                raise UserError("Only cancelled or rejected records can be set to draft.")

    def action_cancel(self):
        for rec in self:
            if rec.state in ['draft', 'confirmed', 'submit_for_approval']:
                rec.state = 'cancel'
            else:
                raise UserError("Only draft, confirmed, or submitted records can be cancelled.")

    def _log_approval_history(self, from_stage, to_stage, note=''):
        for rec in self:
            self.env['producer.approval.history'].sudo().create({
                'from_stage_id': from_stage.id if from_stage else False,
                'to_stage_id': to_stage.id if to_stage else False,
                'user_id': self.env.user.id,
                'model_farmer_id': rec.id,
                'company_id': rec.company_id.id,
                'note': note,
                'date': fields.Datetime.now(),
            })

    def _execute_model_farmer_approval(self):
        """Set is_model_farmer to True on the partner record"""
        for rec in self:
            if rec.farmer_id:
                rec.farmer_id.sudo().write({'is_model_farmer': True})

    def action_approve(self):
        if len(self) > 1:
            stages = self.mapped('approval_stage_id')
            if len(stages) != 1:
                raise UserError(_("You can only bulk approve records that are in the same approval stage!"))

            current_stage = stages[0]
            if not current_stage.approve_in_bulk:
                raise UserError(_("Bulk approval is not allowed for this stage. Please approve one by one!"))

            if self.env.user not in current_stage.user_ids:
                raise UserError(_("You are not allowed to approve this stage!"))

        for rec in self:
            if rec.state != 'submit_for_approval':
                raise UserError("Only records submitted for approval can be approved!")

            current_stage = rec.approval_stage_id
            if not current_stage:
                raise UserError("No approval stage configured for this operation!")

            next_stage = rec.env['approval.line'].sudo().search([
                ('approval_type', '=', 'model_farmer'),
                ('sequence', '>', current_stage.sequence)
            ], order='sequence', limit=1)

            if rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to approve this stage!")

            if next_stage:
                # Move to next approval stage
                rec._log_approval_history(current_stage, next_stage)
                rec.approval_stage_id = next_stage.id
                rec.state = 'submit_for_approval'  # Stay in submit_for_approval for next stage
            else:
                # Final approval - complete the process
                rec._log_approval_history(current_stage, None)
                rec.sudo().write({
                    'is_approved': True,
                    'state': 'approved',
                })
                rec.sudo()._execute_model_farmer_approval()

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('Congratulations! This model farmer application has been approved successfully!'),
                'type': 'success',
                'sticky': False,
                'next': {
                    'type': 'ir.actions.client',
                    'tag': 'soft_reload',
                },
            }
        }

    def action_view_farmer(self):
        """View the farmer record"""
        self.ensure_one()
        return {
            'name': f'Farmer: {self.farmers_name}',
            'type': 'ir.actions.act_window',
            'res_model': 'res.partner',
            'res_id': self.farmer_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.constrains('farmer_id', 'state')
    def _check_farmer_validity(self):
        """Validate if the farmer is eligible for model farmer status"""
        for rec in self:
            if rec.state in ['draft', 'confirmed'] and rec.farmer_id:
                if rec.farmer_id.is_model_farmer:
                    raise UserError(f"Farmer {rec.farmer_id.name} is already a model farmer.")

                existing_requests = self.search([
                    ('farmer_id', '=', rec.farmer_id.id),
                    ('state', 'in', ['draft', 'confirmed', 'submit_for_approval']),
                    ('id', '!=', rec.id)
                ])
                if existing_requests:
                    raise UserError(f"There is already a pending model farmer request for {rec.farmer_id.name}")

    def action_reject(self):
        """Open reject wizard"""
        for rec in self:
            if rec.state != 'submit_for_approval':
                raise UserError("Only records submitted for approval can be rejected.")

            current_stage = rec.approval_stage_id
            if not current_stage:
                raise UserError("No approval stage configured for this operation.")

            if rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to reject at this stage.")

        return {
            'name': 'Reject Model Farmer Application',
            'type': 'ir.actions.act_window',
            'res_model': 'model.farmer.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_model_farmer_id': self.id}
        }

    def action_go_back_approval(self):
        """Send Back to previous approval stage"""
        for rec in self:
            if rec.state != 'submit_for_approval':
                raise UserError("Only records submitted for approval can be sent back.")

            current_stage = rec.approval_stage_id
            if not current_stage:
                raise UserError("No approval stage configured for this operation.")

            if rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to send back at this stage.")

        # Open the send back wizard
        return {
            'name': 'Send Back',
            'type': 'ir.actions.act_window',
            'res_model': 'producer.send.back.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'active_model': self._name,
                'active_id': self.id,
            }
        }

    def action_sent_back(self, notes='', company_id=None):
        """Actual send back logic called from wizard"""
        for rec in self:
            if rec.state != 'submit_for_approval':
                raise UserError("Only records submitted for approval can be sent back.")

            current_stage = rec.approval_stage_id
            if not current_stage:
                raise UserError("No approval stage configured for this operation.")

            if rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to send back at this stage.")

            # Find previous stage
            previous_stage = rec.env['approval.line'].sudo().search([
                ('approval_type', '=', 'model_farmer'),
                ('sequence', '<', current_stage.sequence)
            ], order='sequence desc', limit=1)

            if previous_stage:
                # Move to previous approval stage
                note_text = f'Sent back for revision'
                if notes:
                    note_text += f': {notes}'
                rec._log_approval_history(current_stage, previous_stage, note=note_text)
                rec.approval_stage_id = previous_stage.id
                rec.state = 'submit_for_approval'  # Stay in submit_for_approval
            else:
                # If no previous stage, send back to confirmed state
                # Find the first stage to allow resubmission
                first_stage = rec.env['approval.line'].sudo().search([
                    ('approval_type', '=', 'model_farmer'),
                    ('company_id', '=', rec.company_id.id),
                ], order='sequence asc', limit=1)

                note_text = f'Sent back to confirmation stage'
                if notes:
                    note_text += f': {notes}'
                rec._log_approval_history(current_stage, None, note=note_text)
                rec.write({
                    'approval_stage_id': first_stage.id if first_stage else False,
                    'state': 'confirmed'
                })

    def unlink(self):
        for rec in self:
            if rec.state not in ('draft', 'cancel'):
                raise UserError("Only draft records can be deleted!")

        return super(ModelFarmer, self).unlink()


class ModelFarmerRejectWizard(models.TransientModel):
    _name = 'model.farmer.reject.wizard'
    _description = 'Model Farmer Reject Wizard'

    model_farmer_id = fields.Many2one('model.farmer', string='Model Farmer Application', required=True)
    rejection_reason = fields.Text(string='Rejection Reason', required=True)

    def action_reject_application(self):
        """Reject the model farmer application with reason"""
        self.ensure_one()
        if self.model_farmer_id:
            # Log rejection in approval history
            self.model_farmer_id._log_approval_history(
                self.model_farmer_id.approval_stage_id,
                None,
                note=f'Rejected: {self.rejection_reason}'
            )

            # Update the application state to rejected
            self.model_farmer_id.sudo().write({
                'state': 'rejected',
                'approval_stage_id': False,
                'remarks': f"{self.model_farmer_id.remarks or ''}\n\nRejection Reason: {self.rejection_reason}".strip()
            })

        return {'type': 'ir.actions.act_window_close'}
