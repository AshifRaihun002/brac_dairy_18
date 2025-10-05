from odoo import models, fields, api, _


class AttpApprovalHistory(models.Model):
    _name = 'attp.approval.history'
    _description = 'Advance To Third Party Approval History'

    name = fields.Char(string="Name")
    date = fields.Datetime(string="Date")
    from_stage_id = fields.Many2one('approval.line', string="From Stage",
                                    domain="[('approval_type', '=', 'advance_to_third_party'), ('company_id', '=', company_id)]", readonly=True)
    to_stage_id = fields.Many2one('approval.line', string="To Stage",
                                  domain="[('approval_type', '=', 'advance_to_third_party'), ('company_id', '=', company_id)]", readonly=True)
    user_id = fields.Many2one('res.users', string="User")
    notes = fields.Text(string="Notes")
    attp_id = fields.Many2one('advance.third.party', string="Advance To Third Party Ref")
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
