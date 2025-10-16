from odoo import models, fields


# class ResCompanyInherit(models.Model):
#     _inherit = 'res.company'
#
#
#     farmer_inactivity_days = fields.Integer(
#         string="Farmer Inactivity Days",
#         default=30,
#         help="Number of days without milk collection before a farmer is automatically deactivated."
#     )
#
#     farmer_notification_days = fields.Integer(
#         string="Notification Days Before Deactivation",
#         default=3,
#         help="Number of days before deactivation to send notification email to the farmer."
#     )
#

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'


    farmer_inactivity_days = fields.Integer(
        string="Farmer Inactivity Days",
        help="Number of days without milk collection before a farmer is automatically deactivated.",
        readonly=False)

    farmer_notification_days = fields.Integer(
        string="Notification Days Before Deactivation",
        help="Number of days before deactivation to send notification email to the farmer.",
        eadonly=False)
