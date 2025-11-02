from odoo import models, fields, api, _


class ResCompany(models.Model):
    _inherit = 'res.company'

    active_price_chart_id = fields.Many2one('milk.price.chart', string="Active Price Chart")
    active_chemical_consumption_id = fields.Many2one('chemical.consumption', string="Active Chemical Consumption")
    chemical_consumption_location_id = fields.Many2one('stock.location', string="Chemical Consumption Location",
                                                       domain="[('usage', '=', 'inventory')]")
    milk_source_location_id = fields.Many2one('stock.location', string="Milk Source Location",
                                              domain="[('usage', '=', 'supplier')]")
    milk_collection_journal_id = fields.Many2one('account.journal', string="Milk Collection Journal", domain="[('company_id', '=', company_id)]", check_company=True)
    collection_bonus_journal_id = fields.Many2one('account.journal', string="Collection Bonus Journal", domain="[('company_id', '=', company_id)]", check_company=True)
    collection_bonus_payable_account_id = fields.Many2one('account.account', string="Collection Bonus Payable Account", check_company=True)
    bonus_amount = fields.Float(string="Collection Bonus Amount (Per Ltr)")


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    active_price_chart_id = fields.Many2one('milk.price.chart', string="Active Price Chart",
                                            related='company_id.active_price_chart_id', readonly=False)
    active_chemical_consumption_id = fields.Many2one('chemical.consumption', string="Active Chemical Consumption",
                                                     related='company_id.active_chemical_consumption_id', readonly=False)
    chemical_consumption_location_id = fields.Many2one('stock.location', string="Chemical Consumption Location",
                                                       related='company_id.chemical_consumption_location_id', readonly=False,
                                                       domain="[('usage', '=', 'inventory'), ('company_id', '=', company_id)]")
    milk_source_location_id = fields.Many2one('stock.location', string="Milk Source Location",
                                              related='company_id.milk_source_location_id', readonly=False,
                                              domain="[('usage', '=', 'supplier')]")
    milk_collection_journal_id = fields.Many2one('account.journal', string="Milk Collection Journal",
                                                 related='company_id.milk_collection_journal_id', readonly=False, domain="[('company_id', '=', company_id)]", check_company=True)
    collection_bonus_journal_id = fields.Many2one('account.journal', string="Collection Bonus Journal",
                                                  related='company_id.collection_bonus_journal_id', readonly=False, domain="[('company_id', '=', company_id)]", check_company=True)
    collection_bonus_payable_account_id = fields.Many2one('account.account', string="Collection Bonus Payable Account",
                                                          related='company_id.collection_bonus_payable_account_id', readonly=False,
                                                          check_company=True)
    bonus_amount = fields.Float(string="Collection Bonus Amount (Per Ltr)", related='company_id.bonus_amount',
                                readonly=False)
    carrying_cost = fields.Float(string="Carrying Cost", default=1.5, config_parameter='milk_collection.carrying_cost')
    commission = fields.Float(string="Commission", default=1, config_parameter='milk_collection.commission')
    milk_purchase_incentive = fields.Float(string="Milk Purchase Incentive", default=0, config_parameter='milk_collection.milk_purchase_incentive')


