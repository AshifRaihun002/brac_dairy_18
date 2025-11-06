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

    notification_reminder_days = fields.Float(
        string="Notification Reminder Days",
        config_parameter='producer_management.notification_reminder_days',
        default=2.0,
        help="Number of days before the update deadline to send reminder."
    )
    update_info_days = fields.Float(
        string="Update Info Days",
        config_parameter='producer_management.update_info_days',
        default=30.0,
        help="Allowed number of days for society manager to update survey info."
    )

    farmer_payable_account_id = fields.Many2one(
        string="Farmer Payable Account",
        comodel_name="account.account",
        config_parameter='producer_management.farmer_payable_account_id',
        help="Account to be used for farmer payments."
    )
