from odoo import models, fields, api, _
from odoo.exceptions import UserError


class ProducerTransfer(models.Model):
    _name = "producer.transfer"
    _description = "Producer Transfer"
    # _rec_name = "producer_id"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(
        string="Transfer Reference",
        required=True,
        copy=False,
        readonly=True,
        default='New'
    )

    producer_id = fields.Many2one(
        comodel_name="res.partner",
        string="Producer (SM/Farmer)",
        domain=[('|'),('is_farmer', '=', True),('is_society_manager', '=', True), ('active_status', '=', 'active')],
        required=True,
        check_company=True
    )

    producer_code = fields.Char(string="System Code", related='producer_id.producer_code', store=True, readonly=True)
    legacy_id = fields.Char(string="Producer Code", compute='_compute_legacy_id', store=True, readonly=True)
    new_legacy_id = fields.Char(string="New Producer Code")

    mobile = fields.Char(string="Mobile", related='producer_id.mobile', store=True, readonly=True)

    address = fields.Text(string="Address")

    @api.onchange('producer_id')
    def _onchange_producer_id(self):
        if self.producer_id:
            self.address = self.producer_id.contact_address

    company_id = fields.Many2one(
        "res.company",
        string="Current Chilling Center",
        default=lambda self: self.env.company.id,
        readonly=True
    )

    current_collection_point_id = fields.Many2one(
        'stock.warehouse',
        string="Current Collection Point",
        related='producer_id.collection_point_id',
        store=True,
    )


    company_id_code = fields.Char(string="Chilling Center Code", related='company_id.cc_code', store=True, readonly=True)

    new_chilling_center_id = fields.Many2one(
        "res.company",
        string="Chilling Center to Transfer"
    )

    new_collection_point_id = fields.Many2one(
        'stock.warehouse',
        string="Collection Point to Transfer",
    )

    transfer_date = fields.Date(
        string="Transfer Date",
        default=fields.Date.context_today,
        required=True
    )

    remarks = fields.Text(string="Remarks")

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('approved', 'Approved'),
        ('done', 'Transferred'),
        ('cancel', 'Cancelled'),
    ], default='draft', string="Status", tracking=True)

    is_approved = fields.Boolean(string="Is Approved", default=False)

    approval_stage_id = fields.Many2one(
        'approval.line',
        string="Approval Stage",
        compute="_compute_transfer_stage",
        store=True,
        readonly=True,
        help="Current approval stage."
    )

    # Add approval history
    producer_transfer_approval_history_line_ids = fields.One2many(
        'producer.approval.history',
        'producer_transfer_id',
        string="Producer Transfer Approval History",
    )

    # @api.constrains('new_legacy_id')
    # def _check_new_legacy_id(self):
    #     for rec in self:
    #         if rec.new_legacy_id and rec.new_legacy_id == rec.legacy_id:
    #             raise UserError(_("New Legacy ID must be different from the current Legacy ID!"))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('producer.transfer.seq') or 'New'
        return super(ProducerTransfer, self).create(vals_list)

    # @api.depends('producer_id')
    # def _compute_company_id(self):
    #     for record in self:
    #         record.company_id = record.producer_id.company_id if record.producer_id else False

    @api.depends('producer_id')
    def _compute_legacy_id(self):
        for record in self:
            record.legacy_id = record.producer_id.chilling_center_producer_code if record.producer_id else False

    @api.depends('company_id')
    def _compute_transfer_stage(self):
        for rec in self:
            approval = self.env['approval.line'].search(
                [
                    ('approval_type', '=', 'pt'),
                ],
                order="sequence asc",
                limit=1,
            )
            rec.approval_stage_id = approval

    def _log_approval_history(self, from_stage, to_stage, note=''):
        """Log approval history for producer transfer"""
        for rec in self:
            self.env['producer.approval.history'].sudo().create({
                'from_stage_id': from_stage.id if from_stage else False,
                'to_stage_id': to_stage.id if to_stage else False,
                'user_id': self.env.user.id,
                'producer_transfer_id': rec.id,
                'company_id': rec.company_id.id,
                'note': note,
                'date': fields.Datetime.now(),
            })

    def action_confirm(self):
        for rec in self:
            if rec.state == 'draft':
                rec.state = 'confirmed'
            else:
                raise UserError("Only draft transfers can be confirmed.")

    def action_set_to_draft(self):
        for rec in self:
            if rec.state in ['confirmed', 'cancel']:
                rec.state = 'draft'
                rec._compute_transfer_stage()
            else:
                raise UserError("Only confirmed or cancelled transfers can be reset to draft.")

    def action_cancel(self):
        for rec in self:
            if rec.state in ['draft', 'confirmed']:
                rec.state = 'cancel'
            else:
                raise UserError("Only draft or confirmed transfers can be cancelled.")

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
                raise UserError("No approval stage configured!")

            if rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to approve this stage!")

            next_stage = rec.env['approval.line'].search([
                ('approval_type', '=', 'pt'),
                ('sequence', '>', current_stage.sequence)
            ], order='sequence', limit=1)

            if next_stage:
                rec._log_approval_history(current_stage, next_stage)
                rec.write({
                    'approval_stage_id': next_stage.id,
                    'state': 'confirmed'
                })
            else:
                rec._log_approval_history(current_stage, None)
                rec.write({
                    'is_approved': True,
                    'state': 'approved'
                })

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('Congratulations! This transfer request has been approved successfully!'),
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
            if rec.state not in ['confirmed', 'approved']:
                raise UserError("Only confirmed or approved records can be sent back.")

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
            if rec.state not in ['confirmed', 'approved']:
                raise UserError("Only confirmed or approved records can be sent back.")

            current_stage = rec.approval_stage_id
            if not current_stage:
                raise UserError("No approval stage configured for this operation.")

            if rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to send back at this stage.")

            # Find previous stage
            previous_stage = rec.env['approval.line'].sudo().search([
                ('approval_type', '=', 'pt'),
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
                    'state': 'confirmed'
                })
            else:
                # If no previous stage, send back to draft state
                # Find the first stage to allow resubmission
                first_stage = rec.env['approval.line'].sudo().search([
                    ('approval_type', '=', 'pt'),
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
        """Open reject wizard"""
        for rec in self:
            if rec.state not in ['confirmed', 'approved']:
                raise UserError("Only confirmed or approved records can be rejected.")

            current_stage = rec.approval_stage_id
            if not current_stage:
                raise UserError("No approval stage configured for this operation.")

            if rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to reject at this stage.")

        return {
            'name': 'Reject Producer Transfer',
            'type': 'ir.actions.act_window',
            'res_model': 'producer.transfer.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_producer_transfer_id': self.id}
        }

    def action_transfer(self):
        for rec in self:
            if not rec.new_legacy_id:
                raise UserError("You must provide a new legacy ID for the producer.")
            if rec.state != 'approved':
                raise UserError("You must approve the transfer before completing it.")

            rec.producer_id.sudo().write({
                'company_id': rec.new_collection_point_id.company_id.id,
                'collection_point_id': rec.new_collection_point_id.id,
                'chilling_center_producer_code': rec.new_legacy_id
            })
            self.env['producer.transfer.history'].sudo().create({
                'producer_id': rec.producer_id.id,
                'transfer_date': rec.transfer_date or fields.Date.context_today(self),
                'source_company_id': rec.company_id.id,
                'destination_company_id': rec.new_collection_point_id.company_id.id,
                'source_collection_point_id': rec.current_collection_point_id.id or False,
                'destination_collection_point_id': rec.new_collection_point_id.id,
                'previous_legacy_id': rec.legacy_id or '',
                'new_legacy_id': rec.new_legacy_id or '',
                'transfer_id': rec.id
            })
            rec.state = "done"
            rec.message_post(
                body=_("Producer %s transferred to %s (%s).") %
                     (rec.producer_id.name, rec.new_chilling_center_id.name, rec.new_collection_point_id.name)
            )

    def unlink(self):
        for rec in self:
            if rec.state not in ('draft', 'cancel'):
                raise UserError("Only draft or cancelled records can be deleted!")

        return super(ProducerTransfer, self).unlink()


class ProducerTransferRejectWizard(models.TransientModel):
    _name = 'producer.transfer.reject.wizard'
    _description = 'Producer Transfer Reject Wizard'

    producer_transfer_id = fields.Many2one('producer.transfer', string='Producer Transfer', required=True)
    rejection_reason = fields.Text(string='Rejection Reason', required=True)

    def action_reject(self):
        """Reject the producer transfer with reason"""
        self.ensure_one()
        if self.producer_transfer_id:
            # Log rejection in approval history
            self.producer_transfer_id._log_approval_history(
                self.producer_transfer_id.approval_stage_id,
                None,
                note=f'Rejected: {self.rejection_reason}'
            )

            # Update the transfer state to cancelled
            self.producer_transfer_id.sudo().write({
                'state': 'cancel',
                'approval_stage_id': False,
                'remarks': f"{self.producer_transfer_id.remarks or ''}\n\nRejection Reason: {self.rejection_reason}".strip()
            })

        return {'type': 'ir.actions.act_window_close'}
