from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class SentBackWizard(models.TransientModel):
    _name = 'sent.back.wizard'
    _description = 'Sent Back Wizard'

    note = fields.Text(string='Note')

    def send_back(self):
        requisition_id = self.env.context.get('active_id')
        requisition = self.env['brac.purchase.requisition'].browse(requisition_id)
        if not requisition_id:
            raise ValidationError(_("No requisition associated with this record."))

        current_stage_sequence = requisition.stage_id.sequence

        # Find the previous stage in the same approval config
        previous_stage = self.env['approval.line'].sudo().search(
            [
                ('config_id', '=', requisition.stage_id.config_id.id),
                ('sequence', '<', current_stage_sequence),
            ], order = 'sequence desc', limit=1
        )

        if previous_stage:
            # Update the stage_id of the requisition to the previous stage

            # Log the send back action in approval history
            self.env['req.approval.history'].create({
                'action_type': 'sent_back',
                'requisition_id': requisition_id,
                'stage_id': requisition.stage_id.id,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now(),
                'note' : self.note
            })
            requisition.write({'stage_id': previous_stage.id})
        else:
            raise ValidationError(_("No previous stage found to send back."))