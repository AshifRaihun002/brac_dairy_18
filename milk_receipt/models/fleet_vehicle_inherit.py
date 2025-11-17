# -*- coding: utf-8 -*-
from odoo import models, fields, api

class FleetVehicleInherit(models.Model):
    _inherit = 'fleet.vehicle'

    cip_status = fields.Selection([
        ('clean', 'Clean'),
        ('requires_sterilization', 'Requires Sterilization'),
        ('requires_full_cip', 'Requires Full CIP'),
        ('unknown', 'Unknown')
    ], string='CIP Status', default='unknown', tracking=True,
       help="Current CIP status of the vehicle:"
            "\n- Clean: Recently cleaned (less than 24 hours)"
            "\n- Requires Sterilization: 24-48 hours since last cleaning"
            "\n- Requires Full CIP: More than 48 hours since last cleaning"
            "\n- Unknown: No cleaning record found")
