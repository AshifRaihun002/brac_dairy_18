from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class SendBackWizard(models.TransientModel):
    _name = 'send.back.wizard'
    _description = 'Send Back Wizard'

    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    note = fields.Text(string='Note')

    def send_back(self):
        """ Generic reusable send back process """
        active_model = self.env.context.get('active_model')
        active_id = self.env.context.get('active_id')

        if not active_model or not active_id:
            raise ValidationError(_("No active record found."))

        record = self.env[active_model].browse(active_id)

        if not record:
            raise ValidationError(_("Record not found."))

        if not hasattr(record, "stage_id"):
            raise ValidationError(_("This model has no stage_id field."))

        current_stage_sequence = record.stage_id.sequence

        # Find the previous stage in the same approval config
        previous_stage = self.env['approval.line'].sudo().search(
            [
                ('config_id', '=', record.stage_id.config_id.id),
                ('sequence', '<', current_stage_sequence),
            ],
            order='sequence desc',
            limit=1
        )

        if not previous_stage:
            raise ValidationError(_("No previous stage found to send back."))

        # Detect correct history model (assumed naming convention or relation)
        history_model_name = getattr(record, "_history_model", None)
        if not history_model_name:
            raise ValidationError(_(
                "History model is not defined for %s. "
                "Please define `_history_model` in the model."
            ) % active_model)

        # Create history record in the model’s own history table
        self.env[history_model_name].create({
            'action_type': 'sent_back',
            'requisition_id': record.id,   # You can adjust this field per model
            'stage_id': record.stage_id.id,
            'user_id': self.env.user.id,
            'date': fields.Datetime.now(),
            'note': self.note
        })

        # Move to previous stage
        record.write({'stage_id': previous_stage.id})
