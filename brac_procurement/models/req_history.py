from datetime import datetime
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ApprovalHistory(models.Model):
    _name = 'req.approval.history'
    _rec_name = 'requisition_id'
    _description = 'Approval History'

    date = fields.Datetime('Date', default=fields.Datetime.now)
    stage_id = fields.Many2one('approval.line', string='Approval Stage')
    user_id = fields.Many2one('res.users', 'Action Taken By', default=lambda self: self.env.user)
    action_type = fields.Selection(
        [
            ('authorized', 'Authorized'),
            ('sent_back', 'Sent Back'),
            ('reset_to_draft', 'Review')
        ],
        required=True
    )
    requisition_id = fields.Many2one(
        comodel_name='brac.purchase.requisition',
        string="Requisition Reference",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False)
    note = fields.Text('Note', translate=True)





