from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
from datetime import datetime


class ResAccountMove(models.Model):
    _inherit = 'account.move'

    vendor_procurement_rating_ids = fields.One2many(
        'vendor.rating.procurement', 'move_id', string='Vendor Rating(Procurement)'
    )


    @api.model
    def default_get(self, field_list):
        res = super().default_get(field_list)

        company_id = self.env.company.id

        # --- Store Criteria ---
        procurement_criteria = self.env['vendor.criteria.rating'].search([
            ('type', '=', 'procurement'),
            ('company_id', '=', company_id)
        ])
        res['vendor_procurement_rating_ids'] = [
            (0, 0, {
                'point': crit.point,
                'criteria_id': crit.id,
                'weight': crit.weight,
                'score': 0.0,
                'comment': '',
                'company_id': company_id,
            }) for crit in procurement_criteria
        ]
        return res


class VendorRatingProcurement(models.Model):
    _name = 'vendor.rating.procurement'
    _description = 'Vendor Rating Procurement'

    move_id = fields.Many2one('account.move', string='Picking')
    point = fields.Char(string='Point')
    weight = fields.Float(string='Weight(%)')
    score = fields.Float(string='Score')
    weight_score = fields.Float(sting='Width_Score', compute='_compute_weight_score', store=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    criteria_id = fields.Many2one(
        'vendor.criteria.rating', string='Criteria', domain="[('type', '=', 'quality'), ('company_id', '=', company_id)]"
    )
    comment = fields.Text(string='Comment')

    @api.depends('weight', 'score')
    def _compute_weight_score(self):
        for rec in self:
            try:
                rec.weight_score = (rec.weight / 100) * rec.score
            except ZeroDivisionError:
                rec.weight_score = 0.0

