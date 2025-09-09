from odoo import models, fields, api
from datetime import datetime, timedelta


class ReplenishmentReportWizard(models.TransientModel):
    _name = 'replenishment.report.wizard'
    _description = 'Replenishment Report Wizard'

    date_from = fields.Date(string='From Date', required=True, default=fields.Date.context_today)
    date_to = fields.Date(string='To Date', required=True, default=fields.Date.context_today)
    location_id = fields.Many2one('stock.location', string='Location', domain="[('usage', '=', 'internal')]")
    include_all_locations = fields.Boolean(string='Include All Locations', default=True)
    show_only_critical = fields.Boolean(string='Show Only Critical Products', default=True)

    @api.onchange('include_all_locations')
    def _onchange_include_all_locations(self):
        if self.include_all_locations:
            self.location_id = False



    def get_report_data(self, data):
        """Get products that need replenishment using optimized SQL query"""
        location_id = data.get('location_id')
        include_all_locations = data.get('include_all_locations', True)
        show_only_critical = data.get('show_only_critical', True)

        # Build the WHERE clause for location
        location_condition = ""
        if location_id and not include_all_locations:
            location_condition = f"AND sq.location_id = {location_id}"

        # SQL query to get products needing replenishment
        query = """
                SELECT 
                    pp.id AS product_id,
                    pp.default_code AS product_code,
                    pt.name->>'en_US' AS product_name,
                    pc.name AS category_name,
                    uu.name->>'en_US' AS uom,
                    pp.standard_price AS standard_price,
                    sl.id AS location_id,
                    sl.complete_name AS location_name,
                    sq.quantity AS current_qty,
                    swo.product_min_qty AS min_qty,
                    swo.product_max_qty AS max_qty
                FROM stock_quant sq
                JOIN product_product pp ON sq.product_id = pp.id
                JOIN product_template pt ON pp.product_tmpl_id = pt.id
                LEFT JOIN product_category pc ON pt.categ_id = pc.id
                LEFT JOIN uom_uom uu ON pt.uom_id = uu.id
                JOIN stock_location sl ON sq.location_id = sl.id
                JOIN stock_warehouse_orderpoint swo ON swo.product_id = pp.id
                WHERE 
                    sl.usage = 'internal'
                    AND swo.product_min_qty > 0
                    AND sq.quantity < swo.product_min_qty
                ORDER BY pt.name, sl.complete_name
            """

        self.env.cr.execute(query)
        rows = self.env.cr.dictfetchall()

        results = []
        for row in rows:
            needed_qty = max(row['min_qty'] - row['current_qty'], 0)
            critical_level = row['current_qty'] < row['min_qty']
            results.append({
                **row,
                'needed_qty': needed_qty,
                'critical_level': critical_level,
            })

        # filter only critical if requested
        if show_only_critical:
            results = [line for line in results if line['critical_level']]

        return results

    def action_generate_report(self):
        self.ensure_one()

        # Prepare the data dict that get_report_data expects
        form_data = {
            'date_from': self.date_from,
            'date_to': self.date_to,
            'location_id': self.location_id.id if self.location_id else False,
            'include_all_locations': self.include_all_locations,
            'show_only_critical': self.show_only_critical,
            'wizard_id': self.id,
        }
        report_data = self.get_report_data(form_data)
        return {
            'type': 'ir.actions.report',
            'report_name': 'brac_procurement.report_replenishment_summary',
            'report_type': 'qweb-pdf',
            'report_file': 'replenishment_module.report_replenishment_summary',
            'data': {
                'ids': self.ids,
                'model': self._name,
                'form': {**form_data, 'report_data': self.get_report_data(form_data)},  # <-- pass form_data here
                'current_time': datetime.now(),
            },
            'context': self.env.context,
            'name': f'Replenishment_Report_{datetime.now().strftime("%Y%m%d_%H%M%S")}',
        }


