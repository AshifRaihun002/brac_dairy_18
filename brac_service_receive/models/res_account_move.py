from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
from datetime import datetime


class ResAccountMove(models.Model):
    _inherit = 'account.move'

    srn_id = fields.Many2one('service.receipt.note', string='SRN')
