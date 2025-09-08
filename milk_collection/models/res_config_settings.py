from odoo import models, fields, api, _


class ResCompany(models.Model):
    _inherit = 'res.company'

    active_price_chart_id = fields.Many2one('milk.price.chart', string="Active Price Chart")
    active_chemical_consumption_id = fields.Many2one('chemical.consumption', string="Active Chemical Consumption")

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    active_price_chart_id = fields.Many2one('milk.price.chart', string="Active Price Chart",
                                            related='company_id.active_price_chart_id', readonly=False)
    active_chemical_consumption_id = fields.Many2one('chemical.consumption', string="Active Chemical Consumption",
                                                     related='company_id.active_chemical_consumption_id', readonly=False)


