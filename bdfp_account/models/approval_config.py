from odoo import api, fields, models, _


class ApprovalConfig(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(selection_add=[('advance_to_third_party', 'Advance to Third Party')],
                                     ondelete={'advance_to_third_party': 'set default'})
