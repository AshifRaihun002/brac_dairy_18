from odoo import api, fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    advance_to_third_party_id = fields.Many2one(
        'advance.third.party',
        string="Advance",
        help="Related Advance Third Party record."
    )
