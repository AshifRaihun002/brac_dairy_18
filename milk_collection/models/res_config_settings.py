from odoo import models, fields, api, _


class ResCompany(models.Model):
    _inherit = 'res.company'

    active_price_chart_id = fields.Many2one('milk.price.chart', string="Active Price Chart")

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    active_price_chart_id = fields.Many2one('milk.price.chart', string="Active Price Chart",
                                            related='company_id.active_price_chart_id', readonly=False)


