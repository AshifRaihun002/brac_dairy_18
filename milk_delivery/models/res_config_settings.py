from odoo import models, fields, api, _


class ResCompanyInherit(models.Model):
    _inherit = 'res.company'

    milk_transit_location_id = fields.Many2one('stock.location', string="Milk Transit Location",
                                              domain="[('usage', '=', 'transit')]")

    # test_field = fields.Char(string="Test Field")


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    milk_transit_location_id = fields.Many2one('stock.location', string="Milk Transit Location",
                                              related='company_id.milk_transit_location_id', readonly=False,
                                              domain="['&','|', ('usage', '=', 'transit'), ('company_id', '=', company_id), ('company_id', '=', False)]")
