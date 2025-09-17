from odoo import models, fields, api, _


class ResCompanyInherit(models.Model):
    _inherit = 'res.company'

    milk_transit_location_id = fields.Many2one('stock.location', string="Milk Transit Location",
                                              domain="[('usage', '=', 'transit')]")

    litre_to_kg_factor = fields.Float(
        string="Litre to Kilogram (conversion factor)",
        digits=(12, 2),
        default=1.027,
        help="Multiply litres by this factor to get kilograms (kg = litres × factor)."
    )


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    milk_transit_location_id = fields.Many2one('stock.location', string="Milk Transit Location",
                                              related='company_id.milk_transit_location_id', readonly=False,
                                              domain="['&','|', ('usage', '=', 'transit'), ('company_id', '=', company_id), ('company_id', '=', False)]")
    
    litre_to_kg_factor = fields.Float(
        string="Litre to Kilogram (conversion factor)",
        digits=(12, 3), default=1.027,
        help="Multiply litres by this factor to get kilograms (kg = litres × factor).",
        related='company_id.litre_to_kg_factor', readonly=False )

    @api.model
    def get_values(self):
        res = super().get_values()
        factor = self.env['ir.config_parameter'].sudo().get_param('milk_delivery.litre_to_kg_factor', default=1.027)
        res.update(litre_to_kg_factor=float(factor))
        return res

    def set_values(self):
        super().set_values()
        self.env['ir.config_parameter'].sudo().set_param('milk_delivery.litre_to_kg_factor', self.litre_to_kg_factor)