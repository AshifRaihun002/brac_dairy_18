import pytz
from datetime import datetime
from collections import defaultdict

from odoo import api, models


class QCReport(models.AbstractModel):
    _name = 'report.brac_receive.res_stock_picking_template'
    _description = 'Quality Control Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env['stock.picking'].browse(docids)
        grouped_lines = []
        for picking in docs:
            product_dict = defaultdict(lambda: {'supplied': 0.0, 'accepted': 0.0, 'rejected': 0.0, 'line': None})
            for line in picking.move_ids:
                product = line.product_id
                supplied = line.product_uom_qty or 0.0
                accepted = line.quantity or 0.0
                rejected = supplied - accepted

                product_dict[product.id]['supplied'] += supplied
                product_dict[product.id]['accepted'] += accepted
                product_dict[product.id]['rejected'] += rejected
                product_dict[product.id]['line'] = line  # store for name, code, uom, etc.

            # convert to list
            grouped_lines = [{'product': v['line'].product_id,
                              'uom': v['line'].product_uom,
                              'description': v['line'].description_picking,
                              'supplied': v['supplied'],
                              'accepted': v['accepted'],
                              'rejected': v['rejected']}
                             for v in product_dict.values()]

        return {
            'doc_ids': docids,
            'doc_model': 'stock.picking',
            'data': data,
            'docs': docs,
            'company': self.env.user.company_id,
            'current_time': self.get_user_local_time(),
            'grouped_lines': grouped_lines,
        }

    def get_user_local_time(self):
        # Get the user's timezone
        user_tz = self.env.user.tz or 'UTC'

        # Get the current UTC time
        utc_time = datetime.now(pytz.utc)

        # Convert the current time to the user's timezone
        user_time = utc_time.astimezone(pytz.timezone(user_tz))

        return user_time
