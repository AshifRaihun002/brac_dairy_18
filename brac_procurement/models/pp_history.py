from datetime import datetime
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ProcurementApprovalHistory(models.Model):
    _name = 'pp.approval.history'
    _inherit = ['mail.thread']
    _description = 'PP Approval History'

    date = fields.Datetime('Date', default=fields.Datetime.now)
    user_id = fields.Many2one('res.users', 'User', default=lambda self: self.env.user)
    action_type = fields.Selection(
        [
            ('create', 'Create'),
            ('approval', 'Approval'),
            ('cancel', 'Cancel'),
            ('reset', 'Reset'),
            ('send_back', 'Send Back'),
        ],
        required=True
    )
    pp_id = fields.Many2one(
        comodel_name='procurement.process',
        string="PP Reference",
        required=True,
        ondelete='cascade',  # Ensure that related records are handled
        index=True,
        copy=False
    )
    note = fields.Text('Note', translate=True)
