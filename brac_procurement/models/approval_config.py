from odoo import models, fields, api, _


class ApprovalConfig(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(
        selection_add=[('requisition', 'Requisition')], ondelete={'requisition': 'set default'}
    )
    approval_subtype = fields.Selection(
        [
            ('central', 'Via Supply Chain'),
            ('local', 'BS Own Purchase')
         ], string='Approval Subtype'
    )


class ApprovalLine(models.Model):
    _inherit = 'approval.line'


