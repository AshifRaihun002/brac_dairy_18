from odoo import models, fields, api, _
from odoo.exceptions import UserError


class FarmerBill(models.Model):
    _inherit = 'farmer.bill'

    def button_make_payment(self):
        pass