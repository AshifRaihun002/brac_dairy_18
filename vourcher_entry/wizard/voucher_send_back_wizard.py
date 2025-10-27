from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

class SentBackWizardInvoice(models.TransientModel):
    _name = 'sent.back.wizard.voucher'

    note = fields.Text(string='Note')

    def send_back_voucher(self):
        voucher_id = self.env.context.get('active_id')
        voucher = self.env['voucher.entry'].browse(voucher_id)
        if not voucher_id:
            raise ValidationError(_("No requisition associated with this record."))

        current_stage_sequence = voucher.stage_id.sequence

        # Find the previous stage in the same approval config
        previous_stage = self.env['approval.line'].sudo().search(
            [
                ('config_id', '=', voucher.stage_id.config_id.id),
                ('sequence', '<', current_stage_sequence),
            ], order = 'sequence desc', limit=1
        )

        if previous_stage and self.env.user in previous_stage.user_ids:
            # Update the stage_id of the requisition to the previous stage

            # Log the send back action in approval history
            self.env['voucher.approval.history'].create({
                'action_type': 'sent_back',
                'voucher_id': voucher_id,
                'stage_id': voucher.stage_id.id,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now(),
                'note': self.note,
            })
            voucher.write({'stage_id': previous_stage.id})
        elif previous_stage and self.env.user not in previous_stage.user_ids:
            raise UserError("You are not allowed to approve this stage.")
        else:
            raise ValidationError(_("No previous stage found to send back."))