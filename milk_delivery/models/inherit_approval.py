from odoo import models, fields, api

class ApprovalConfig(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(
        selection_add=[
            ('milk_tanker_requisition', "Milk Tanker Requisition")
        ],
        ondelete={
            'milk_tanker_requisition': 'set default'
        }
    )

