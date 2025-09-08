from odoo import models, fields, api

class ApprovalConfig(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(
        selection_add=[
            ('farmer', 'Farmer Registration'),
            ('sm', 'Society Manager Registration'),
            ('pt', 'Producer Transfer'),
            ('activate', 'Producer Reactivation'),
            ('deactivate', 'Producer Deactivation'),
            ('model_farmer', 'Model Farmer Application')
        ],
        ondelete={
            'farmer': 'set default',
            'sm': 'set default',
            'pt': 'set default',
            'activate': 'set default',
            'deactivate': 'set default',
            'model_farmer': 'set default',
        }
    )
