import pytz
from datetime import datetime
from num2words import num2words

from odoo import api, models

class RequestForQuotationVendorReport(models.AbstractModel):
    _name = 'report.brac_procurement.report_request_for_quotation_vendor'
    _description = 'Request For Quotation Vendor Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['rfq.vendor.assignment'].browse(docids)

        # Calculate subtotal from the RFQ lines
        subtotal = 0
        approval_date = ""

        for doc in docs:
            if doc.rfq_id:
                subtotal = sum(line.subtotal for line in doc.rfq_id.line_ids)
                # Get approval date from RFQ
                if doc.rfq_id.rfq_approval_history_ids:
                    approval_date = doc.rfq_id.rfq_approval_history_ids[-1].date.strftime('%d/%m/%Y %I:%M %p')
                break

        account_word = self.amount_to_word(subtotal)

        return {
            'doc_ids': docids,
            'doc_model': 'rfq.vendor.assignment',
            'data': data,
            'docs': docs,
            'order_line_total': account_word.upper(),
            'company': self.env.user.company_id,
            'current_time': self.get_user_local_time(),
            'stage_date': approval_date
        }

    def get_user_local_time(self):
        # Get the user's timezone
        user_tz = self.env.user.tz or 'UTC'

        # Get the current UTC time
        utc_time = datetime.now(pytz.utc)

        # Convert the current time to the user's timezone
        user_time = utc_time.astimezone(pytz.timezone(user_tz))

        return user_time

    @staticmethod
    def amount_to_word(number, currency='BDT'):
        # Convert the number to words using num2words
        amount_in_words = num2words(number, lang='en')  # Use 'en_IN' for the Indian numbering system

        # Customize the output based on your requirements
        if currency == 'BDT':
            amount_in_words += ' TAKA ONLY.'
        elif currency == 'USD':
            amount_in_words += ' DOLLARS ONLY.'
        # Add more currencies as needed
        return amount_in_words