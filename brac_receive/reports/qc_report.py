import pytz
from datetime import datetime

from odoo import api, models


class QCReport(models.AbstractModel):
    _name = 'report.brac_receive.res_stock_picking_template'
    _description = 'Quality Control Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['stock.picking'].browse(docids)

        return {
            'doc_ids': docids,
            'doc_model': 'stock.picking',
            'data': data,
            'docs': docs,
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
