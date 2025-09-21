from odoo import models, fields, api, _


class ApprovalConfig(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(
        selection_add=[('requisition', 'Requisition')], ondelete={'requisition': 'set default'}
    )
    approval_subtype = fields.Selection(
        [
            ('local', 'Local Purchase'),
            ('central', 'HO'),
            ('factory', 'Factory'),
         ], string='Approval Subtype'
    )
    approval_dept = fields.Many2one('hr.department', string='Procurement Department', domain="[('is_procurement', '=', True)]")


class ApprovalLine(models.Model):
    _inherit = 'approval.line'


