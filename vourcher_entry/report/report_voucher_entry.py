from odoo import api, models
from num2words import num2words
from datetime import datetime
import pytz


class VoucherEntryReport(models.AbstractModel):
    _name = 'report.vourcher_entry.report_debit_voucher_entry'
    _description = 'Voucher Entry Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['voucher.entry'].browse(docids)
        account_word = self.amount_to_word(docs.amount)

        return {
            'doc_ids': docids,
            'doc_model': 'voucher.entry',
            'data': data,
            'docs': docs,
            'total_amount': account_word.upper(),
            'company': self.env.user.company_id,
            'current_time': self.get_user_local_time(),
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
        print(amount_in_words+'******')
        # Customize the output based on your requirements
        if currency == 'BDT':
            amount_in_words += ' TAKA ONLY.'
        elif currency == 'USD':
            amount_in_words += ' DOLLARS ONLY.'
        # Add more currencies as needed
        return amount_in_words


class CreditEntryReport(models.AbstractModel):
    _name = 'report.vourcher_entry.report_credit_voucher_entry'
    _description = 'Credit Voucher Entry Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['voucher.entry'].browse(docids)
        account_word = self.amount_to_word(docs.amount)

        return {
            'doc_ids': docids,
            'doc_model': 'voucher.entry',
            'data': data,
            'docs': docs,
            'total_amount': account_word.upper(),
            'company': self.env.user.company_id,
            'current_time': self.get_user_local_time(),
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
        print(amount_in_words+'******')
        # Customize the output based on your requirements
        if currency == 'BDT':
            amount_in_words += ' TAKA ONLY.'
        elif currency == 'USD':
            amount_in_words += ' DOLLARS ONLY.'
        # Add more currencies as needed
        return amount_in_words



class TrasnferEntryReport(models.AbstractModel):
    _name = 'report.vourcher_entry.transfer_voucher_entry'
    _description = 'Transfer Voucher Entry Report'

    @api.model
    def _get_report_values(self, docids, data=None):

        docs = self.env['voucher.entry'].browse(docids)
        account_word = self.amount_to_word(docs.amount)
        filtered_docs = docs.filtered(lambda d: d.voucher_type == 'transfer_voucher')

        return {
            'doc_ids': docids,
            'doc_model': 'voucher.entry',
            'data': data,
            'docs': filtered_docs,
            'total_amount': account_word.upper(),
            'company': self.env.user.company_id,
            'current_time': self.get_user_local_time(),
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
        print(amount_in_words+'******')
        # Customize the output based on your requirements
        if currency == 'BDT':
            amount_in_words += ' TAKA ONLY.'
        elif currency == 'USD':
            amount_in_words += ' DOLLARS ONLY.'
        # Add more currencies as needed
        return amount_in_words
