import re
import base64
from datetime import datetime
from base64 import b85decode

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError


class NotificationAwardLetter(models.Model):
    _inherit = 'notification.award.letter'

    quotation_order_id = fields.Many2one(
        'cs.quotation.order', string='Quotation Order'
    )
    is_ps_create = fields.Boolean(
        string='PS Created', default=False,
        compute='create_performance_security')

    @api.depends('ps_number', 'ps_amount', 'ps_date')
    def create_performance_security(self):
        for rec in self:
            security_vals = {
                'qo_id': rec.quotation_order_id.id,
                'ps_number': rec.ps_number,
                'ps_amount': rec.ps_amount,
                'ps_date': rec.ps_date
            }

            # Search for an existing performance security linked to this record
            res_ps = self.env['performance.security'].search([('noal_id', '=', self.id)], limit=1)

            # Update if exists, otherwise create
            if res_ps:
                res_ps.write(security_vals)
            else:
                security_vals['noal_id'] = self.id
                self.env['performance.security'].create(security_vals)

            # Mark as created to avoid duplicate processing
            rec.is_ps_create = True

