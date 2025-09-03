from datetime import datetime
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class RfqApprovalHistory(models.Model):
    _name = 'rfq.approval.history'
    _description = 'RFQ Approval History'

    date = fields.Datetime('Date', default=fields.Datetime.now)
    stage_id = fields.Many2one('approval.line', string='Approval Stage')
    user_id = fields.Many2one('res.users', 'Action Taken By', default=lambda self: self.env.user)
    action_type = fields.Selection(
        [
            ('create', 'Create'),
            ('authorized', 'Authorized'),
            ('sent_back', 'Sent Back'),
            ('review', 'Review')
        ],
        required=True
    )
    rfq_id = fields.Many2one(
        comodel_name='request.for.quotation',
        string="RFQ Reference",
        required=True,
        # Ensure that related records are handled
        index=True,
        copy=False
    )
    note = fields.Text('Note', translate=True)


class ApprovalLine(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(selection_add=[('rfq', 'RFQ')], ondelete={'rfq': 'set default'})
