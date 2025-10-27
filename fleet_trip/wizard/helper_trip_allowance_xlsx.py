# -*- coding: utf-8 -*-
from odoo import models, _
from datetime import datetime

class HelperWiseTripAllowanceXlsx(models.AbstractModel):
    _name = 'report.fleet_trip.report_helper_trip_allowance_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Helper Wise Trip Allowance XLSX Report'

    def generate_xlsx_report(self, workbook, data, wizard):
        """
        Generates Helper Wise Trip Allowance XLSX using data from wizard.get_helper_report_data().
        """
        report_data = data.get('report_data', [])

        # Styles
        title_style = workbook.add_format({'bold': True, 'align': 'center', 'font_size': 14, 'text_wrap': True, 'valign': 'vcenter'})
        header_style = workbook.add_format({'bold': True, 'align': 'center', 'border': 1})
        text_center = workbook.add_format({'align': 'center', 'border': 1})
        text_left = workbook.add_format({'align': 'left', 'border': 1})
        bold_right = workbook.add_format({'bold': True, 'align': 'right', 'border': 1})
        bold_center = workbook.add_format({'bold': True, 'align': 'center', 'border': 1})
        bold_left = workbook.add_format({'bold': True, 'align': 'left'})

        # Worksheet
        sheet = workbook.add_worksheet('Helper Trip Allowance')

        # Title
        date_start = wizard.date_from.strftime('%d.%m.%Y')
        date_end = wizard.date_to.strftime('%d.%m.%Y')

        sheet.merge_range('A1:G1', f"{wizard.company_id.name}", title_style)
        sheet.merge_range('A2:G2', f"Helper Wise Trip Allowance Report from {date_start} - {date_end}", title_style)
        sheet.set_row(1, 25)

        row = 4

        # Column Headers
        headers = [
            'Helper Pin', 'Helper Name', 'Total Trips', 'Total Locations',
            'Total Distance (KM)', 'Trip Allowance (Tk)', 'Company'
        ]
        for col, header in enumerate(headers):
            sheet.write(row, col, header, header_style)
            sheet.set_column(col, col, 20)
        row += 1

        # Write data rows
        grand_trips = grand_distance = grand_allowance = 0
        for rec in report_data:
            sheet.write(row, 0, rec.get('pin') or '', text_center)
            sheet.write(row, 1, rec.get('helper_name') or '', text_left)
            sheet.write(row, 2, rec.get('trip_count') or 0, text_center)
            sheet.write(row, 3, rec.get('total_locations') or '', text_left)
            sheet.write(row, 4, rec.get('total_distance', 0), text_center)
            sheet.write(row, 5, rec.get('total_allowance', 0), text_center)
            sheet.write(row, 6, rec.get('company') or '', text_left)

            grand_trips += rec.get('trip_count', 0)
            # grand_distance += rec.get('distance_covered', 0)
            grand_distance += rec.get('total_distance', 0)
            grand_allowance += rec.get('total_allowance', 0)
            row += 1

        # Grand Total
        sheet.write(row, 1, "Grand Total", bold_right)
        sheet.write(row, 2, grand_trips, bold_center)
        sheet.write(row, 4, grand_distance, bold_center)
        sheet.write(row, 5, grand_allowance, bold_center)
