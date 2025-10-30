from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class ReqReviewWizard(models.TransientModel):
    _name = 'req.review.wizard'
    _description = 'Review Wizard'

    note = fields.Text(string='Note')

    def req_review_wizard(self):
        """Review wizard for Purchase Requisitions.
        It will take note and state -> `approval_pending` and stage_id -> `1st option`.
        REQ-`is_review` -> True.
        And only access user will be edit lines `product price` only.
        """

        requisition_id = self.env.context.get('active_id')
        requisition = self.env['brac.purchase.requisition'].browse(requisition_id)

        if not requisition:
            raise ValidationError(_("No requisition associated with this record."))

        # Validation: Check if the requisition is already in 'done' state
        if requisition.state != 'done':
            raise UserError(_('Only completed requisitions can be reviewed and reset.'))

        # Find the first stage in the approval workflow
        approval_config = self.env["approval.config"].search([("approval_type", "=", 'requisition')], limit=1)
        if not approval_config:
            raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))

        # Fetch the first stage by finding the minimum sequence stage
        first_stage = self.env['approval.line'].sudo().search(
            [('config_id', '=', approval_config.id)],
            order='sequence asc',
            limit=1
        )

        if not first_stage:
            raise UserError(_('No stages are defined for the requisition workflow.'))

        # Reset the requisition to the first stage and back to draft
        requisition.write({
            'stage_id': first_stage.id,
            'state': 'draft'
        })
        requisition.line_ids.write({'state': 'draft'})

        # Prepare history data for the reset
        history_data = {
            'action_type': 'reset_to_draft',
            'requisition_id': requisition.id,
            'stage_id': first_stage.id,
            'user_id': self.env.user.id,
            'note': self.note,
            'date': fields.Datetime.now()
        }
        self.env['req.approval.history'].create(history_data)
        requisition.is_review = True


class FAReviewWizard(models.TransientModel):
    _name = 'fa.review.wizard'
    _description = 'Review Wizard'

    note = fields.Text(string='Note')

    def fa_review_wizard(self):
        """Review wizard for Framework Agreement.
        It will take note and state -> `approval_pending` and stage_id -> `1st option`.
        REQ-`is_review` -> True.
        And only access user will be edit lines `product price` only.
        """

        fa_id = self.env.context.get('active_id')
        fa_obj = self.env['framework.agreement'].browse(fa_id)

        approval_config = self.env["approval.config"].search([("approval_type", "=", 'fp')], limit=1)
        if not approval_config:
            raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))

        first_stage = self.env['approval.line'].sudo().search(
            [('config_id', '=', approval_config.id)],
            order='sequence asc',
            limit=1
        )

        if not first_stage:
            raise UserError(_('No stages are defined for the requisition workflow.'))

        # Reset the requisition to the first stage and back to draft
        fa_obj.write({
            'stage_id': first_stage.id,
            'state': 'approval_pending'
        })
        # update history model with review note
        self.env['fp.approval.history'].create({
            'fp_id': fa_obj.id,
            'stage_id': fa_obj.stage_id.id,
            'user_id': self.env.user.id,
            'date': fields.Datetime.now(),
            'action_type': 'review',  # This could vary depending on your workflow
            'note': self.note
        })
        fa_obj.is_review = True


class RFQReviewWizard(models.TransientModel):
    _name = 'rfq.review.wizard'
    _description = 'Review Wizard'

    note = fields.Text(string='Note')

    def rfq_review_wizard(self):
        """Review wizard for Request for Quotation.
        It will take note and state -> `approval_pending` and stage_id -> `1st option`.
        RFQ-`is_review` -> True.
        And only access user will be edit lines `Specification` only.
        """

        rfq_id = self.env.context.get('active_id')
        rfq_obj = self.env['request.for.quotation'].browse(rfq_id)

        if not rfq_obj:
            raise ValidationError(_("No RFQ associated with this record."))

        # Validation: Check if the rfq is already in 'done' state
        if rfq_obj.state != 'done':
            raise UserError(_('Only completed RFQ can be reviewed and reset.'))

        # Find the first stage in the approval workflow
        approval_config = self.env["approval.config"].search([("approval_type", "=", 'rfq')], limit=1)
        if not approval_config:
            raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))

        # Fetch the first stage by finding the minimum sequence stage
        first_stage = self.env['approval.line'].sudo().search(
            [('config_id', '=', approval_config.id)],
            order='sequence asc',
            limit=1
        )

        if not first_stage:
            raise UserError(_('No stages are defined for the requisition workflow.'))

        # Reset the rfq to the first stage and back to draft
        rfq_obj.write({
            'stage_id': first_stage.id,
            'state': 'approval_pending'
        })
        rfq_obj.line_ids.write({'state': 'approval_pending'})

        # Prepare history data for the reset
        history_data = {
            'action_type': 'review',
            'rfq_id': rfq_obj.id,
            'stage_id': first_stage.id,
            'user_id': self.env.user.id,
            'note': self.note,
            'date': fields.Datetime.now()
        }
        self.env['rfq.approval.history'].create(history_data)
        rfq_obj.is_review = True

class CSReviewWizard(models.TransientModel):
    _name = 'cs.review.wizard'
    _description = 'Comparative Statement Review Wizard'

    note = fields.Text(string='Note', required=True)

    def action_cs_review(self):
        """Reset CS to approval pending, first stage, and record review history."""
        self.ensure_one()
        cs_id = self.env.context.get('active_id')
        cs_obj = self.env['comparative.statement'].browse(cs_id)

        if not cs_obj:
            raise ValidationError(_("No Comparative Statement associated with this record."))

        # Validation: Only 'done' can be reviewed
        if cs_obj.state != 'done':
            raise UserError(_('Only approved Comparative Statements can be reviewed.'))

        # Find approval config for CS
        approval_config = self.env["approval.config"].search([
            ("approval_type", "=", 'cs'),
            ('company_id', '=', cs_obj.company_id.id)
        ], limit=1)

        if not approval_config:
            raise ValidationError(_("No Approval Configuration found for Comparative Statement."))

        # Get first approval stage
        first_stage = self.env['approval.line'].sudo().search(
            [('config_id', '=', approval_config.id)],
            order='sequence asc',
            limit=1
        )
        if not first_stage:
            raise UserError(_('No stages defined for this approval workflow.'))

        cs_obj.keep_sendback_history(first_stage, cs_obj.stage_id, self.note)

        # Update CS to first stage and set state to approval_pending
        cs_obj.write({
            'stage_id': first_stage.id,
            'state': 'approval_pending'
        })

        # Record history
        # history_data = {
        #     'action_type': 'review',
        #     'res_model': 'comparative.statement',
        #     'res_id': cs_obj.id,
        #     'stage_id': first_stage.id,
        #     'user_id': self.env.user.id,
        #     'note': self.note,
        #     'company_id': cs_obj.company_id.id,
        #     'date': fields.Datetime.now(),
        # }
        # self.env['approval.history'].create(history_data)

        # Mark the record as reviewed
        cs_obj.message_post(body=_("Comparative Statement reviewed and sent back to first approval stage."))

        return {'type': 'ir.actions.act_window_close'}
