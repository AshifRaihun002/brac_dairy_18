from odoo import api, fields, models, _


class ResPartner(models.Model):
    _inherit = 'res.partner'

    advance_to_third_party_ids = fields.One2many('advance.third.party', 'partner_id', string="Advance To Third Party")
    advance_to_third_party_count = fields.Integer(string="Advance To Third Party Count",
                                                  compute="_compute_advance_to_third_party_count", store=True)

    @api.depends('advance_to_third_party_ids')
    def _compute_advance_to_third_party_count(self):
        for rec in self:
            rec.advance_to_third_party_count = len(rec.advance_to_third_party_ids) if rec.advance_to_third_party_ids else 0

    def button_view_advance_to_third_party(self):
        return {
            'name': _('Advance To Third Party'),
            'view_mode': 'list,form',
            'res_model': 'advance.third.party',
            'type': 'ir.actions.act_window',
            'domain': [('partner_id', '=', self.id)],
            'context': {'create': False, 'delete': False, 'edit': False},
        }
