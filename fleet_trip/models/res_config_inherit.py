# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError

class ResConfigSettings(models.TransientModel):
    """
    Inherit ResConfigSettings to add compensation rates for drivers and helpers.
    """
    _inherit = 'res.config.settings'

    driver_per_km_compensation = fields.Float(
        string='Driver Per KM Compensation',
        config_parameter='fleet_trip.driver_per_km_compensation',
        help="The amount to be paid to drivers per kilometer for completed trips."
    )
    helper_per_km_compensation = fields.Float(
        string='Helper Per KM Compensation',
        config_parameter='fleet_trip.helper_per_km_compensation',
        help="The amount to be paid to helpers per kilometer for completed trips."
    )

    fuel_price = fields.Float(
        string='Fuel Price per Litre',
        config_parameter='fleet_trip.fuel_price',
        help="The price of fuel per litre for completed trips."
    )