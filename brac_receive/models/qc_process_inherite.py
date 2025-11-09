from odoo import models, fields, api, _

class QualityAlert(models.Model):
    _inherit = "quality.check"


    def action_set_to_draft(self):
        """Reset to draft-like state (To do) + move to first stage."""
        for rec in self:
            rec.write({'quality_state':'none'})