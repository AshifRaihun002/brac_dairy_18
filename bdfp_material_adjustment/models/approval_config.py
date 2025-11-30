from odoo import models, fields, api, _


class ApprovalConfig(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(selection_add=[('material_adjustment', 'Material Adjustment')],
                                     ondelete={'material_adjustment': 'set default'})


class MaterialApprovalHistory(models.Model):
    _name = 'material.approval.history'
    _description = 'Material Approval History'

    name = fields.Char(string="Name")
    date = fields.Datetime(string="Date")
    from_stage_id = fields.Many2one('approval.line', string="From Stage", readonly=True)
    to_stage_id = fields.Many2one('approval.line', string="To Stage", readonly=True)
    user_id = fields.Many2one('res.users', string="User")
    notes = fields.Text(string="Notes")
    material_adjustment_id = fields.Many2one('raw.material.adjustment', string="Material Adjustment Ref")
