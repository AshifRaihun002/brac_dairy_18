from odoo import models, fields, _


class ApprovalHistoryInherit(models.Model):
    _inherit = 'approval.history'

    tanker_requisition_id = fields.Many2one(
        'milk.tanker.requisition',
        string='Tanker Requisition',
        store=True,
        index=True
    )

    # action_type = fields.Selection(
    #     [
    #         ('create', 'Create'),
    #         ('authorized', 'Authorized'),
    #         ('sent_back', 'Sent Back'),
    #         ('review', 'Review'),
    #     ]
    # )
    action_type = fields.Selection(selection_add=[
        ('draft', 'Reset to Draft',),
        ('confirmed', 'Confirm'),
        ('cancel', 'Cancel'),

    ], ondelete={'draft': 'cascade', 'cancel': 'cascade'})