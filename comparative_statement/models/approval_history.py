from odoo import models, fields, api, _


class RfqApprovalHistory(models.Model):
    _name = 'cs.approval.history'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'analytic.mixin']
    _description = _('CS Approval History')

    stage_id = fields.Many2one('approval.line', string=_('Approval Stage'))
    user_id = fields.Many2one('res.users', _('Action Taken By'), default=lambda self: self.env.user)
    action_type = fields.Selection(
        [
            ('create', 'Create'),
            ('authorized', 'Authorized'),
            ('sent_back', 'Sent Back')
        ],
        required=True
    )
    note = fields.Text('Note', translate=True)
    cs_id = fields.Many2one(
        'comparative.statement',
        string="CS Reference"
    )


class ApprovalLine(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(
        selection_add=[('cs', 'Comparative Statement')], ondelete={'cs': 'set default'}
    )

