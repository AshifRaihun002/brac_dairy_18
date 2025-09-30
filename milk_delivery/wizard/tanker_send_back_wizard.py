from odoo import api, fields, models


class TankerSendBackWizard(models.TransientModel):
    _name = 'tanker.send.back.wizard'
    _description = 'Tanker Requisition Send Back'

    notes = fields.Text(string="Send Back Notes")
    company_id = fields.Many2one('res.company', string='Company')

    @api.model
    def default_get(self, fields_list):
        res = super(TankerSendBackWizard, self).default_get(fields_list)
        active_model = self.env.context.get('active_model')
        active_id = self.env.context.get('active_id')
        if active_model == 'milk.tanker.requisition':
            record = self.env[active_model].sudo().browse(active_id)
            res['company_id'] = record.company_id.id
        return res

    def button_confirm_sent_back(self):
        active_model = self.env.context.get('active_model')
        active_id = self.env.context.get('active_id')
        record = self.env[active_model].sudo().browse(active_id)
        record.action_sent_back(notes=self.notes, company_id=self.company_id.id)
        return {'type': 'ir.actions.act_window_close'}
