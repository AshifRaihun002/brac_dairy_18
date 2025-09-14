from odoo import models, fields, api

class ApprovalConfig(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(
        selection_add=[
            ('internal', 'Internal Loan'),
            ('external', 'External Loan'),
        ],
        ondelete={
            'internal': 'set default',
            'external': 'set default',
        }
    )


class LoanApprovalHistory(models.Model):
    _name = 'loan.approval.history'
    _description = 'Loan Approval History'

    date = fields.Datetime('Date', default=fields.Datetime.now)
    from_stage_id = fields.Many2one('approval.line', string='From Approval Stage')
    to_stage_id = fields.Many2one('approval.line', string='To Approval Stage')
    user_id = fields.Many2one('res.users', string='User', default=lambda self: self.env.user)
    loan_management_id = fields.Many2one(
        comodel_name='loan.management',
        string="Loan Reference",
        copy=False,
        ondelete='cascade'
    )
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    note = fields.Text(string='Note')
