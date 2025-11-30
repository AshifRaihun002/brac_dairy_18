from odoo import models, fields, api


class SmsCredential(models.Model):
    _name = 'bdfp.sms.credential'
    _description = 'SMS API Credential'

    name = fields.Char(required=True)
    api_key = fields.Char(required=True)
    api_secret = fields.Char(required=True)
    base_url = fields.Char(required=True, default='https://portal.adnsms.com')
    active = fields.Boolean(default=True, string='Active')
