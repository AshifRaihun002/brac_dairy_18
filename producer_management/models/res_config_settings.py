from odoo import models, fields

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'


    farmer_inactivity_days = fields.Integer(
        string="Farmer Inactivity Days", default=30,
        help="Number of days without milk collection before a farmer is automatically deactivated.",
        config_parameter='res.company.farmer_inactivity_days')

    farmer_notification_days = fields.Integer(
        string="Notification Days Before Deactivation", default=3,
        help="Number of days before deactivation to send notification email to the farmer.",
        config_parameter='res.company.farmer_notification_days')
