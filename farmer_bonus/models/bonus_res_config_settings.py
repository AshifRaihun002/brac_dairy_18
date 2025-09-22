from odoo import models, fields


class ResCompanyInherit(models.Model):
    _inherit = 'res.company'

    minimum_procurement_days = fields.Integer(string="Minimum Procurement Days in a Month", default=25)

    min_followup_percentage = fields.Float(
        string="Minimum % of Previous Month for Bonus",
        default=80.0,
        help="Minimum percentage of the previous month's procurement a farmer must supply to be eligible for the next month's bonus (e.g. 80 means if a farmer gave 100L in Jan they must give at least 80L in Feb)."
    )

    deduction_percentage_on_absence = fields.Float(
        string="Deduction % on Absence",
        default=5.0,
        help="Percentage deduction on the bonus for each day a farmer is absent beyond the allowed absence days."
    )


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    minimum_procurement_days = fields.Integer(
        string="Minimum Procurement Days in a Month",
        related='company_id.minimum_procurement_days',
        readonly=False
    )
    min_followup_percentage = fields.Float(
        string="Minimum % of Previous Month for Bonus",
        related='company_id.min_followup_percentage',
        readonly=False
    )
    deduction_percentage_on_absence = fields.Float(
        string="Deduction % on Absence",
        related='company_id.deduction_percentage_on_absence',
        readonly=False
    )
    

