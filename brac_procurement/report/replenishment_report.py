from urllib import parse
from datetime import datetime, timedelta
from markupsafe import Markup

from odoo.http import request
from odoo import api, fields, models, _
import json

from datetime import datetime
import pytz
from odoo import models, api


class ReplenishmentReport(models.AbstractModel):
    _name = 'report.brac_procurement.report_replenishment_summary'
    _description = 'Replenishment Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        # Get the wizard data
        wizard_data = data.get('form', {})

        # Prepare context for the report
        report_data = {
            'doc_ids': docids,
            'doc_model': 'replenishment.report.wizard',
            'data': data,
            'wizard_data': wizard_data,
            'report_data': wizard_data.get('report_data', []),
            'date_from': wizard_data.get('date_from'),
            'date_to': wizard_data.get('date_to'),
            'location_name': self._get_location_name(wizard_data),
            'company': self.env.user.company_id,
            'current_time': self.get_user_local_time(),
            'show_only_critical': wizard_data.get('show_only_critical', True),
        }

        return report_data

    def _get_location_name(self, wizard_data):
        """Get location name for display in the report"""
        location_id = wizard_data.get('location_id')
        include_all_locations = wizard_data.get('include_all_locations', True)

        if include_all_locations:
            return "All Locations"
        elif location_id:
            location = self.env['stock.location'].browse(location_id)
            return location.complete_name if location else "Unknown Location"
        else:
            return "No Location Selected"

    def get_user_local_time(self):
        # Get the user's timezone
        user_tz = self.env.user.tz or 'UTC'

        # Get the current UTC time
        utc_time = datetime.now(pytz.utc)

        # Convert the current time to the user's timezone
        user_time = utc_time.astimezone(pytz.timezone(user_tz))

        return user_time