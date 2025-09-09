from odoo import api, fields, models, _


class ProducerApprovalHistory(models.Model):
    _name = 'producer.approval.history'
    _description = 'Producer Approval History'

    date = fields.Datetime('Date', default=fields.Datetime.now)
    from_stage_id = fields.Many2one('approval.line', string='From Approval Stage')
    to_stage_id = fields.Many2one('approval.line', string='To Approval Stage')
    user_id = fields.Many2one('res.users', string='Action Taken By', default=lambda self: self.env.user)
    registration_id = fields.Many2one(
        comodel_name='producer.registration',
        string="Registration Reference",
        copy=False,
        ondelete='cascade'
    )
    model_farmer_id = fields.Many2one(
        comodel_name='model.farmer',
        string="Model Farmer Reference",
        copy=False,
        ondelete='cascade'
    )
    producer_transfer_id = fields.Many2one(
        comodel_name='producer.transfer',
        string="Producer Transfer Reference",
        copy=False,
        ondelete='cascade'
    )
    producer_status_change_id = fields.Many2one(
        comodel_name='producer.status.change',
        string="Producer Status Change Reference",
        copy=False,
        ondelete='cascade'
    )
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    note = fields.Text(string='Note')
