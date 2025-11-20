from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import timedelta
import logging

_logger = logging.getLogger(__name__)


class ProducerStatusChange(models.Model):
    _name = "producer.status.change"
    _description = "Producer Status Change (Activation/Deactivation)"
    _rec_name = "producer_id"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"

    name = fields.Char(
        string="Reference",
        required=True,
        copy=False,
        readonly=True,
        default="New"
    )

    producer_id = fields.Many2one(
        "res.partner",
        string="Producer",
        required=True,
        tracking=True
    )
    producer_code = fields.Char(
        string="System Code",
        related="producer_id.producer_code",
        store=True,
        readonly=True
    )

    address = fields.Text(
        string="Address" )

    @api.onchange('producer_id')
    def _onchange_farmer_id(self):
        if self.producer_id:
            self.address = self.producer_id.contact_address

    mobile = fields.Char(
        string="Mobile",
        related="producer_id.mobile",
        store=True)


    producer_type = fields.Char(
        string="Producer Type",
        compute="_compute_producer_type",
        store=True,
        readonly=True
    )

    company_id = fields.Many2one(
        "res.company",
        string="Chilling Center",
        related="producer_id.company_id",
        store=True,
        tracking=True
    )

    company_code = fields.Char(
        string="Chilling Center Code",
        related="company_id.cc_code",
        store=True,
        readonly=True
    )

    operation_type = fields.Selection([
        ('activate', 'Activation'),
        ('deactivate', 'Deactivation')
    ], string="Operation Type", required=True, tracking=True)

    current_status = fields.Selection(
        related="producer_id.active_status",
        string="Current Status",
        readonly=True
    )

    reason = fields.Text(
        string="Reason",
        required=True,
        tracking=True
    )

    effective_date = fields.Date(
        string="Effective Date",
        required=True,
        default=fields.Date.context_today,
        tracking=True
    )

    state = fields.Selection([
        ('draft', 'Draft'),
        ('in_progress', 'In Progress'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled')
    ], string="Status", default="draft", tracking=True)

    is_approved = fields.Boolean(string="Is Approved", default=False)

    approval_stage_id = fields.Many2one(
        "approval.line",
        string="Approval Stage",
        compute="_compute_approval_stage",
        store=True,
        readonly=True,
        help="Current approval stage."
    )

    approved_by = fields.Many2one(
        "res.users",
        string="Approved By",
        readonly=True
    )

    approved_date = fields.Datetime(
        string="Approved Date",
        readonly=True
    )

    rejected_by = fields.Many2one(
        "res.users",
        string="Rejected By",
        readonly=True
    )

    rejected_date = fields.Datetime(
        string="Rejected Date",
        readonly=True
    )

    rejection_reason = fields.Text(
        string="Rejection Reason"
    )

    # Add approval history
    producer_status_approval_history_line_ids = fields.One2many(
        'producer.approval.history',
        'producer_status_change_id',
        string="Producer Status Change Approval History",
    )

    # ========== SCHEDULER METHODS FOR AUTO-DEACTIVATION ==========

    @api.model
    def _process_inactive_farmers(self):
        """
        Combined scheduled action to check inactive farmers, send notifications,
        and deactivate as needed. Runs once daily for efficiency.
        """
        _logger.info("Starting farmer inactivity check (notification & deactivation)...")

        companies = self.env['res.company'].search([])
        notification_count = 0
        deactivation_count = 0

        for company in companies:
            # Get values from res.config.settings via config_parameter
            notification_days = int(self.env['ir.config_parameter'].sudo().get_param('res.company.farmer_notification_days', 3))
            inactivity_days = int(self.env['ir.config_parameter'].sudo().get_param('res.company.farmer_inactivity_days', 30))

            # Validate configuration
            if notification_days >= inactivity_days:
                _logger.warning(
                    f"Company {company.name}: Notification days ({notification_days}) "
                    f"must be less than inactivity days ({inactivity_days}). Skipping."
                )
                continue

            today = fields.Date.today()
            deactivation_cutoff = today - timedelta(days=inactivity_days)
            notification_threshold_days = inactivity_days - notification_days

            # Find active farmers in this company
            active_farmers_society_manager = self.env['res.partner'].search(['|',
                ('is_farmer', '=', True),
                ('is_society_manager', '=', True),
                ('active_status', '=', 'active'),
                ('company_id', '=', company.id)
            ])

            _logger.info(f"Processing {len(active_farmers_society_manager)} active farmers/society manager for {company.name}")

            for farmer in active_farmers_society_manager:
                # Skip farmers created recently (within inactivity period)
                if farmer.create_date:
                    farmer_creation_date = farmer.create_date.date()
                    days_since_creation = (today - farmer_creation_date).days

                    if days_since_creation < inactivity_days:
                        continue

                # Find last milk collection for this farmer
                last_collection = self.env['milk.collection.line'].search([
                    ('partner_id', '=', farmer.id),
                    ('state', '=', 'complete')
                ], order='collection_date desc', limit=1)

                # Determine last activity date
                if last_collection:
                    last_activity_date = last_collection.collection_date
                else:
                    # No collection found, use creation date as last activity
                    last_activity_date = farmer.create_date.date() if farmer.create_date else today

                days_inactive = (today - last_activity_date).days

                # Check if farmer should be deactivated
                if last_activity_date <= deactivation_cutoff:
                    # Deactivate the farmer
                    farmer.write({'active_status': 'inactive'})

                    # Log in chatter
                    farmer.message_post(
                        body=_(
                            "Farmer automatically deactivated due to no milk collection "
                            "for %s days. Last collection date: %s"
                        ) % (
                            days_inactive,
                            last_collection.collection_date if last_collection else 'Never'
                        ),
                        subject=_("Automatic Deactivation"),
                        message_type='notification'
                    )

                    # Send deactivation email
                    self._send_deactivation_email(farmer, days_inactive, company)

                    deactivation_count += 1
                    _logger.info(
                        f"Deactivated: {farmer.name} ({farmer.producer_code}) "
                        f"- {days_inactive} days inactive"
                    )

                # Check if farmer should receive notification warning
                elif days_inactive == notification_threshold_days:
                    self._send_notification_email(farmer, notification_days, company)
                    notification_count += 1
                    _logger.info(
                        f"Warning sent: {farmer.name} ({farmer.producer_code}) "
                        f"- {days_inactive} days inactive, {notification_days} days until deactivation"
                    )

        _logger.info(
            f"Farmer inactivity check completed. "
            f"Notifications: {notification_count}, Deactivations: {deactivation_count}"
        )
        return True

    def _send_notification_email(self, farmer, notification_days, company):
        """Send notification email to farmer before deactivation"""
        template = self.env.ref('producer_management.email_template_farmer_deactivation_warning', raise_if_not_found=False)

        if not template:
            _logger.warning("Email template 'email_template_farmer_deactivation_warning' not found")
            return

        if not farmer.email:
            _logger.warning(f"Farmer {farmer.name} ({farmer.producer_code}) has no email address")
            return

        try:
            template.with_context(
                notification_days=notification_days,
                company_name=company.name
            ).send_mail(farmer.id, force_send=True)

            # Log in chatter
            farmer.message_post(
                body=_("Deactivation warning email sent. Farmer will be deactivated in %s days if no milk collection is made.") % notification_days,
                subject=_("Deactivation Warning Sent"),
                message_type='notification'
            )
        except Exception as e:
            _logger.error(f"Failed to send notification email to farmer {farmer.name}: {str(e)}")

    def _send_deactivation_email(self, farmer, inactivity_days, company):
        """Send email notification when farmer is deactivated"""
        template = self.env.ref('producer_management.email_template_farmer_deactivated', raise_if_not_found=False)

        if not template:
            _logger.warning("Email template 'email_template_farmer_deactivated' not found")
            return

        if not farmer.email:
            _logger.warning(f"Farmer {farmer.name} ({farmer.producer_code}) has no email address")
            return

        try:
            template.with_context(
                inactivity_days=inactivity_days,
                company_name=company.name
            ).send_mail(farmer.id, force_send=True)
        except Exception as e:
            _logger.error(f"Failed to send deactivation email to farmer {farmer.name}: {str(e)}")

    # ========== END SCHEDULER METHODS ==========

    @api.depends("producer_id")
    def _compute_producer_type(self):
        for record in self:
            if record.producer_id:
                if record.producer_id.is_society_manager:
                    record.producer_type = "Society Manager"
                elif record.producer_id.is_farmer:
                    record.producer_type = "Farmer"
                else:
                    record.producer_type = ""
            else:
                record.producer_type = False

    @api.depends("operation_type")
    def _compute_approval_stage(self):
        for rec in self:
            if rec.operation_type:
                first_stage = self.env["approval.line"].sudo().search([
                    ("approval_type", "=", rec.operation_type),
                ], order="sequence asc", limit=1)
                rec.approval_stage_id = first_stage
            else:
                rec.approval_stage_id = False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                operation_type = vals.get('operation_type', '')
                if operation_type == 'activate':
                    vals['name'] = self.env['ir.sequence'].next_by_code('producer.activation.seq') or 'New'
                elif operation_type == 'deactivate':
                    vals['name'] = self.env['ir.sequence'].next_by_code('producer.deactivation.seq') or 'New'
        return super().create(vals_list)

    @api.onchange('producer_id')
    def _onchange_producer_id(self):
        if self.producer_id:
            # Suggest operation type based on current status
            if self.producer_id.active_status == 'inactive':
                self.operation_type = 'activate'
            elif self.producer_id.active_status == 'active':
                self.operation_type = 'deactivate'

    def action_submit_for_approval(self):
        """Submit the request for approval"""
        for rec in self:
            if not rec.approval_stage_id:
                raise UserError("No approval stage configured for this operation.")
            rec.write({
                'state': 'in_progress'
            })

    def _log_approval_history(self, from_stage, to_stage, note=''):
        """Log approval history for status change"""
        for rec in self:
            self.env['producer.approval.history'].sudo().create({
                'from_stage_id': from_stage.id if from_stage else False,
                'to_stage_id': to_stage.id if to_stage else False,
                'user_id': self.env.user.id,
                'producer_status_change_id': rec.id,
                'company_id': rec.env.company.id,
                'note': note,
                'date': fields.Datetime.now(),
            })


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
            current_stage = rec.approval_stage_id
            if not current_stage:
                raise UserError("No approval stage configured.")

            if rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")

            # Find next stage
            next_stage = rec.env["approval.line"].search([
                ("approval_type", "=", rec.operation_type),
                ("sequence", ">", current_stage.sequence)
            ], order="sequence", limit=1)

            if next_stage:
                # Move to next stage
                rec._log_approval_history(current_stage, next_stage)
                rec.write({
                    'approval_stage_id': next_stage.id,
                    'state': 'in_progress'
                })
            else:
                # Final approval - execute the operation
                rec._log_approval_history(current_stage, None)
                rec.write({
                    'is_approved': True,
                    'state': 'approved',
                    'approved_by': rec.env.user.id,
                    'approved_date': fields.Datetime.now()
                })
                rec._execute_operation()

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('Congratulations! This request has been approved successfully!'),
                'type': 'success',
                'sticky': False,
                'next': {
                    'type': 'ir.actions.client',
                    'tag': 'soft_reload',
                },
            }
        }

    def action_go_back_approval(self):
        """Send Back to previous approval stage"""
        for rec in self:
            if rec.state != 'in_progress':
                raise UserError("Only records in progress can be sent back.")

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
            if rec.state != 'in_progress':
                raise UserError("Only records in progress can be sent back.")

            current_stage = rec.approval_stage_id
            if not current_stage:
                raise UserError("No approval stage configured for this operation.")

            if rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to send back at this stage.")

            # Find previous stage
            previous_stage = rec.env['approval.line'].sudo().search([
                ('approval_type', '=', rec.operation_type),
                ('sequence', '<', current_stage.sequence)
            ], order='sequence desc', limit=1)

            if previous_stage:
                # Move to previous approval stage
                note_text = f'Sent back for revision'
                if notes:
                    note_text += f': {notes}'
                rec._log_approval_history(current_stage, previous_stage, note=note_text)
                rec.write({
                    'approval_stage_id': previous_stage.id,
                    'state': 'in_progress'
                })
            else:
                # If no previous stage, send back to draft state
                # Find the first stage to allow resubmission
                first_stage = rec.env['approval.line'].sudo().search([
                    ('approval_type', '=', rec.operation_type),
                    ('company_id', '=', rec.env.company.id),
                ], order='sequence asc', limit=1)

                note_text = f'Sent back to draft stage'
                if notes:
                    note_text += f': {notes}'
                rec._log_approval_history(current_stage, None, note=note_text)
                rec.write({
                    'approval_stage_id': first_stage.id if first_stage else False,
                    'state': 'draft'
                })

    def action_reject(self):
        """Reject the request"""
        return {
            'name': 'Reject Request',
            'type': 'ir.actions.act_window',
            'res_model': 'producer.status.change.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_status_change_id': self.id}
        }

    def action_cancel(self):
        """Cancel the request"""
        for rec in self:
            if rec.state not in ['draft', 'in_progress']:
                raise UserError("You can only cancel draft or in-progress requests.")
            rec.write({
                'state': 'cancelled'
            })

    def action_reset_to_draft(self):
        """Reset to draft state"""
        for rec in self:
            rec.write({
                'state': 'draft',
                'approval_stage_id': False,
                'is_approved': False,
                'approved_by': False,
                'approved_date': False,
                'rejected_by': False,
                'rejected_date': False,
                'rejection_reason': False
            })
            rec._compute_approval_stage()


    def _execute_operation(self):
        """Execute the activation/deactivation operation"""
        for rec in self:
            if rec.operation_type == 'activate':
                rec.producer_id.write({'active_status': 'active'})
            elif rec.operation_type == 'deactivate':
                rec.producer_id.write({'active_status': 'inactive'})

            rec._create_status_change_history(rec.operation_type)

    def _create_status_change_history(self, operation_type):
        for rec in self:
            rec.env['producer.status.change.history'].sudo().create({
                'producer_id': rec.producer_id.id,
                'type': operation_type,
                'date': fields.Date.context_today(self),
                'remarks': rec.reason,
                'status_change_id': rec.id,
            })

    def action_view_producer(self):
        """View the producer record"""
        self.ensure_one()
        return {
            'name': f'Producer: {self.producer_id}',
            'type': 'ir.actions.act_window',
            'res_model': 'res.partner',
            'res_id': self.producer_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.constrains('producer_id', 'operation_type', 'state')
    def _check_operation_validity(self):
        """Validate if the operation is valid for current producer status"""
        for rec in self:
            if rec.state in ['draft', 'in_progress'] and rec.producer_id:
                existing_requests = self.search([
                    ('producer_id', '=', rec.producer_id.id),
                    ('state', 'in', ['draft', 'in_progress']),
                    ('id', '!=', rec.id)
                ])
                if existing_requests:
                    raise UserError(f"There is already a pending request for producer {rec.producer_id.name}")

    def unlink(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError("You can only delete draft requests!")

        return super(ProducerStatusChange, self).unlink()


class ProducerStatusChangeRejectWizard(models.TransientModel):
    _name = 'producer.status.change.reject.wizard'
    _description = 'Producer Status Change Reject Wizard'

    status_change_id = fields.Many2one('producer.status.change', string='Status Change Request', required=True)
    rejection_reason = fields.Text(string='Rejection Reason', required=True)

    def action_reject(self):
        # Log rejection in approval history
        self.status_change_id._log_approval_history(
            self.status_change_id.approval_stage_id,
            None,
            note=f'Rejected: {self.rejection_reason}'
        )

        self.status_change_id.write({
            'state': 'rejected',
            'rejected_by': self.env.user.id,
            'rejected_date': fields.Datetime.now(),
            'rejection_reason': self.rejection_reason,
            'approval_stage_id': False
        })
        return {'type': 'ir.actions.act_window_close'}
