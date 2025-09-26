from odoo import models, fields, api

class ApprovalConfig(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(
        selection_add=[
            ('farmer_bonus', 'Farmer Bonus'),
        ],
        ondelete={
            'farmer_bonus': 'set default',
        }
    )



class ApprovalHistoryInherit(models.Model):
    _inherit = 'approval.history'

    farmer_bonus_id = fields.Many2one(
        'farmer.bonus',
        string='Farmer Bonus',
        store=True,
        index=True
    )

