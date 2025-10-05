from odoo import models, fields, api, _
from odoo.exceptions import UserError

class ResConfigSettings(models.TransientModel):
    """
    Inherit ResConfigSettings to add compensation rates for drivers and helpers.
    """
    _inherit = 'res.config.settings'

    weight_tolerance = fields.Float(
        string='Weight Tolerance (Kgs)',
        config_parameter='milk_receipt.weight_tolerance',
        help="The amount of weight tolerance allowed for a trip."
    )
