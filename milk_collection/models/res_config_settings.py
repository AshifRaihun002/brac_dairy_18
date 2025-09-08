from odoo import models, fields, api, _


class ResCompany(models.Model):
    _inherit = 'res.company'

    active_price_chart_id = fields.Many2one('milk.price.chart', string="Active Price Chart")
    active_chemical_consumption_id = fields.Many2one('chemical.consumption', string="Active Chemical Consumption")
    chemical_consumption_location_id = fields.Many2one('stock.location', string="Chemical Consumption Location",
                                                       domain="[('usage', '=', 'inventory_loss')]")
    milk_source_location_id = fields.Many2one('stock.location', string="Milk Source Location",
                                              domain="[('usage', '=', 'supplier')]")


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    active_price_chart_id = fields.Many2one('milk.price.chart', string="Active Price Chart",
                                            related='company_id.active_price_chart_id', readonly=False)
    active_chemical_consumption_id = fields.Many2one('chemical.consumption', string="Active Chemical Consumption",
                                                     related='company_id.active_chemical_consumption_id', readonly=False)
    chemical_consumption_location_id = fields.Many2one('stock.location', string="Chemical Consumption Location",
                                                       related='company_id.chemical_consumption_location_id', readonly=False,
                                                       domain="[('usage', '=', 'inventory_loss'), ('company_id', '=', company_id)]")
    milk_source_location_id = fields.Many2one('stock.location', string="Milk Source Location",
                                              related='company_id.milk_source_location_id', readonly=False,
                                              domain="[('usage', '=', 'supplier'), ('company_id', '=', company_id)]")


