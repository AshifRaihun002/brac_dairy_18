# -*- coding: utf-8 -*-

from odoo import models, api, _, fields
from odoo.exceptions import UserError


class StockMove(models.Model):
    _inherit = 'stock.move'

    # Fields for user input on incoming moves
    fat_percentage = fields.Float(
        string='Fat %',
        digits=(16, 4),
        help="Percentage for reference. Fat (kg) is used for calculation.",
    )
    snf_percentage = fields.Float(
        string='SNF %',
        digits=(16, 4),
        help="Percentage for reference. SNF (kg) is used for calculation.",
    )

    fat_kg = fields.Float(
        string='Fat (kg)',
        digits='Stock Weight',
    )
    snf_kg = fields.Float(
        string='SNF (kg)',
        digits='Stock Weight',
    )

    @api.onchange('quantity', 'fat_kg')
    def _onchange_fat_kg(self):
        """Update percentage if kg is changed."""
        if self.quantity > 0 and self.fat_kg > 0:
            self.fat_percentage = (self.fat_kg / self.quantity) * 100.0

    @api.onchange('quantity', 'snf_kg')
    def _onchange_snf_kg(self):
        """Update percentage if kg is changed."""
        if self.quantity > 0 and self.snf_kg > 0:
            self.snf_percentage = (self.snf_kg / self.quantity) * 100.0

    @api.onchange('quantity', 'fat_percentage')
    def _onchange_fat_percentage(self):
        """Update kg if percentage is changed."""
        if self.quantity > 0 and self.fat_percentage > 0:
            self.fat_kg = self.quantity * (self.fat_percentage / 100.0)

    @api.onchange('quantity', 'snf_percentage')
    def _onchange_snf_percentage(self):
        """Update kg if percentage is changed."""
        if self.quantity > 0 and self.snf_percentage > 0:
            self.snf_kg = self.quantity * (self.snf_percentage / 100.0)
