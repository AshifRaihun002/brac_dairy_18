from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class SentBackWizard(models.TransientModel):
    _name = 'cs.sent.back'
    _description = 'Sent Back Wizard'

    note = fields.Text(string='Note')

    def send_back(self):
        cs_id = self.env.context.get('active_id')
        cs_row = self.env['comparative.statement'].browse(cs_id) if cs_id else None
        if not cs_id:
            raise ValidationError(
                _("No Comparative statement associated with this record.")
            )

        current_stage_sequence = cs_row.stage_id.sequence

        # Find the previous stage in the same approval config
        previous_stage = self.env['approval.line'].sudo().search(
            [
                ('config_id', '=', cs_row.stage_id.config_id.id),
                ('sequence', '<', current_stage_sequence),
            ], order='sequence desc', limit=1
        )

        if previous_stage:
            # Update the stage_id of the requisition to the previous stage

            # Log the send back action in approval history
            self.env['cs.approval.history'].create({
                'stage_id': cs_row.stage_id.id,
                'user_id': self.env.user.id,
                'action_type': 'sent_back',
                'note': self.note,
                'cs_id': cs_id
            })
            cs_row.write({'stage_id': previous_stage.id})
        # elif previous_stage and self.env.user not in previous_stage.user_ids:
        #     raise UserError("You are not allowed to approve this stage.")
        else:
            raise ValidationError(
                _("No previous stage found to send back.")
            )
