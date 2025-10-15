# -*- coding: utf-8 -*-
from odoo import models, _


class FleetTripAllowanceXlsx(models.AbstractModel):
    _name = 'report.fleet_trip.report_fleet_trip_allowance_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Fleet Trip Allowance Summary'

    def generate_xlsx_report(self, workbook, data, wizard):
        report_data = data.get('report_data', [])

        sheet = workbook.add_worksheet("Trip Allowance")

        bold = workbook.add_format({'bold': True})
        title_fmt = workbook.add_format({'bold': True, 'align': 'center'})
        header_fmt = workbook.add_format({'bold': True, 'border': 1, 'align': 'center', 'valign': 'vcenter'})
        cell_fmt = workbook.add_format({'border': 1, 'valign': 'vcenter'})
        num_fmt = workbook.add_format({'border': 1, 'num_format': '#,##0.00', 'valign': 'vcenter'})
        int_fmt = workbook.add_format({'border': 1, 'num_format': '0', 'valign': 'vcenter'})

        # Set column widths
        sheet.set_column(0, 0, 15)  # Driver PIN
        sheet.set_column(1, 1, 30)  # Driver Name
        sheet.set_column(2, 2, 15)  # Trip Count
        sheet.set_column(3, 3, 20)  # Trip Allowance (TK)
        sheet.set_column(4, 4, 25)  # Company Name

        # Header / Title
        title = f"{wizard.company_id.name} - Trip Allowance Summary ({wizard.date_from} to {wizard.date_to})"
        sheet.merge_range(0, 0, 0, 5, title, title_fmt)

        # Table header
        row = 2
        headers = ['Driver PIN', 'Driver Name', 'Trip Qty', 'Distance(KM)', 'Trip Allowance (TK)', 'Company']
        for col, h in enumerate(headers):
            sheet.write(row, col, h, header_fmt)
        row += 1

        # Data rows
        total_trip = 0
        total_allowance = 0.0

        for record in report_data:
            sheet.write(row, 0, str(record.get('pin') or ''), cell_fmt)
            sheet.write(row, 1, record.get('driver_name') or '', cell_fmt)
            sheet.write_number(row, 2, record.get('trip_count') or 0, int_fmt)
            sheet.write_number(row, 3, record.get('distance_covered') or 0, int_fmt)
            sheet.write_number(row, 4, record.get('total_allowance') or 0.0, num_fmt)
            sheet.write(row, 5, record.get('company') or '', cell_fmt)
        #
            total_trip += record.get('trip_count') or 0
            total_allowance += record.get('total_allowance') or 0.0
            row += 1
        #
        # # Grand Total row
        sheet.write(row, 1, 'Grand Total', bold)
        sheet.write_number(row, 2, total_trip, int_fmt)
        sheet.write_number(row, 4, total_allowance, num_fmt)


class HelperWiseTripAllowanceXlsx(models.AbstractModel):
    _name = 'report.fleet_trip.report_helper_trip_allowance_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Helper Wise Trip Allowance Summary'

    def generate_xlsx_report(self, workbook, data, wizard):
        report_data = data.get('report_data', [])

        sheet = workbook.add_worksheet("Helper Trip Allowance")

        bold = workbook.add_format({'bold': True})
        title_fmt = workbook.add_format({'bold': True, 'align': 'center'})
        header_fmt = workbook.add_format({'bold': True, 'border': 1, 'align': 'center', 'valign': 'vcenter'})
        cell_fmt = workbook.add_format({'border': 1, 'valign': 'vcenter'})
        num_fmt = workbook.add_format({'border': 1, 'num_format': '#,##0.00', 'valign': 'vcenter'})
        int_fmt = workbook.add_format({'border': 1, 'num_format': '0', 'valign': 'vcenter'})

        # Set column widths
        sheet.set_column(0, 0, 15)  # Helper PIN
        sheet.set_column(1, 1, 30)  # Helper Name
        sheet.set_column(2, 2, 15)  # Trip Count
        sheet.set_column(3, 3, 20)  # Trip Allowance (TK)
        sheet.set_column(4, 4, 25)  # Company Name

        # Header / Title
        title = _("Helper Wise Trip Allowance Summary ({} to {})").format(
            wizard.date_from, wizard.date_to
        )
        sheet.merge_range(0, 0, 0, 5, title, title_fmt)

        # Table header
        row = 2
        headers = ['Helper PIN', 'Helper Name', 'Trip Count', 'Distance', 'Trip Allowance (TK)', 'Company']
        for col, h in enumerate(headers):
            sheet.write(row, col, h, header_fmt)
        row += 1

        # Data rows
        total_trip = 0
        total_allowance = 0.0

        for record in report_data:
            sheet.write(row, 0, str(record.get('pin') or ''), cell_fmt)
            sheet.write(row, 1, record.get('helper_name') or '', cell_fmt)
            sheet.write_number(row, 2, record.get('trip_count') or 0, int_fmt)
            sheet.write_number(row, 3, record.get('distance_covered') or 0, int_fmt)
            sheet.write_number(row, 4, record.get('total_allowance') or 0.0, num_fmt)
            sheet.write(row, 5, record.get('company') or '', cell_fmt)

            total_trip += record.get('trip_count') or 0
            total_allowance += record.get('total_allowance') or 0.0
            row += 1

        # Grand Total row
        sheet.write(row, 1, 'Grand Total', bold)
        sheet.write_number(row, 2, total_trip, int_fmt)
        sheet.write_number(row, 4, total_allowance, num_fmt)
