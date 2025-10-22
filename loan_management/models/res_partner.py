from odoo import api, fields, models, _


class ResPartner(models.Model):
    _inherit = 'res.partner'

    loan_management_ids = fields.One2many('loan.management', 'partner_id', string='Loans')
    loan_count = fields.Integer(compute='_compute_loan_count', string='Number of Loans', store=True)

    @api.depends('loan_management_ids')
    def _compute_loan_count(self):
        for rec in self:
            rec.loan_count = len(rec.loan_management_ids) if rec.loan_management_ids else 0

    def button_view_farmer_loans(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Loans',
            'res_model': 'loan.management',
            'view_mode': 'list,form',
            'domain': [('partner_id', '=', self.id)],
            'context': {'create': False, 'delete': False, 'edit': False}
        }

