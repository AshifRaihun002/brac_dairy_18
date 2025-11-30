import requests
import json
from odoo import models, fields, api
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)


class SmsTracker(models.Model):
    _name = 'bdfp.sms.tracker'
    _description = 'SMS Tracker'
    _order = 'id desc'

    partner_id = fields.Many2one('res.partner', string='Receiver')
    mobile = fields.Char(string='Phone Number')
    status_code = fields.Char(string='Status')
    response_message = fields.Char(string='Response Message')
    date = fields.Datetime(string='Date', default=fields.Datetime.now)
    sms_uid = fields.Char(string='SMS UID')
    campaign_uid = fields.Char(string='Campaign UID')
    message = fields.Text(string='Message')
    status = fields.Selection([('sent', 'Sent'), ('failed', 'Failed')], string='Send Status')

    def send_sms(self):
        partner = self.partner_id
        mobile = self.mobile or partner.mobile

        cred = self.env['bdfp.sms.credential'].search([('active', '=', True)], limit=1)
        if not cred:
            raise UserError("No Active SMS API Credential Found!")

        url = f"{cred.base_url}/api/v1/secure/send-sms"

        payload = {
            'api_key': cred.api_key,
            'api_secret': cred.api_secret,
            'request_type': 'SINGLE_SMS',
            'message_type': 'TEXT',
            'mobile': mobile,
            'message_body': self.message,
        }

        headers = {'Accept': 'application/json'}

        self.status = 'failed'

        try:
            response = requests.post(url, headers=headers, data=payload, timeout=30)
            resp_json = response.json()

            if resp_json.get('api_response_code') == 200:
                self.status = 'sent'
                self.sms_uid = resp_json.get('sms_uid')
                self.campaign_uid = resp_json.get('campaign_uid')
                self.status_code = resp_json.get('api_response_code')
                self.response_message = resp_json.get('api_response_message')

        except Exception as e:
            self.status = 'failed'

            _logger.error("SMS sending failed: %s", e)

        # self.sudo().create({
        #     'partner_id': partner.id,
        #     'mobile': mobile,
        #     'status_code': resp_json.get('status_code'),
        #     'response_message': resp_json.get('message'),
        #     'sms_uid': resp_json.get('sms_uid'),
        #     'campaign_uid': resp_json.get('campaign_uid'),
        #     'status': send_status,
        #     'message': self.message,
        #     'date': fields.Datetime.now(),
        # })
