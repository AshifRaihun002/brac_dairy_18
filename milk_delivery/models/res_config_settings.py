from odoo import models, fields


class ResCompanyInherit(models.Model):
    _inherit = 'res.company'

    milk_transit_location_id = fields.Many2one('stock.location', string="Milk Transit Location",
                                               domain="[('usage', '=', 'transit')]")

    litre_to_kg_factor = fields.Float(
        string="Litre to Kilogram (conversion factor)",
        digits=(12, 3),
        default=1.027,
        help="Multiply litres by this factor to get kilograms (kg = litres × factor)."
    )
    
    active_qc_chemical_consumption_id = fields.Many2one(
        'qc.chemical.consumption',
        string="Active QC Chemical Consumption",
        help="Active chemical consumption configuration for quality check"
    )
    
    addition_1 = fields.Float(
        string="Additional Price (Per Ltr)",
        digits=(12, 2),
        default=0.0,
        help="Additional amount to be added per liter in invoice calculation"
    )


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    milk_transit_location_id = fields.Many2one('stock.location', string="Milk Transit Location",
                                              related='company_id.milk_transit_location_id', readonly=False,
                                              domain="['&','|', ('usage', '=', 'transit'), ('company_id', '=', company_id), ('company_id', '=', False)]")

    litre_to_kg_factor = fields.Float(
        string="Litre to Kilogram (conversion factor)",
        digits=(12, 3),
        help="Multiply litres by this factor to get kilograms (kg = litres × factor).",
        related='company_id.litre_to_kg_factor', readonly=False )
    
    active_qc_chemical_consumption_id = fields.Many2one(
        'qc.chemical.consumption',
        string="Active QC Chemical Consumption",
        related='company_id.active_qc_chemical_consumption_id',
        readonly=False,
        domain="[('company_id', '=', company_id)]",
        help="Active chemical consumption configuration for quality check"
    )
    
    addition_1 = fields.Float(
        string="Additional Price (Per Ltr)",
        digits=(12, 2),
        help="Additional amount to be added per liter in invoice calculation",
        related='company_id.addition_1',
        readonly=False
    )
