from odoo import fields, models, api


class FleetVehicleChamberInherit(models.Model):
    _inherit = 'fleet.vehicle'

    # Chamber Lock Number Information
    chamber_fc_lock_no = fields.Char(string="Chamber FC Lock No")
    chamber_mc_lock_no = fields.Char(string="Chamber MC Lock No")
    chamber_rc_lock_no = fields.Char(string="Chamber RC Lock No")
