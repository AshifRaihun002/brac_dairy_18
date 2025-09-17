# -*- coding: utf-8 -*-
from odoo import models
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT

class FleetTripAllowanceXlsx(models.AbstractModel):
    _name = 'report.fleet_trip.report_fleet_trip_allowance_xlsx'
    _inherit = 'report.report_xlsx.abstract'

    def generate_xlsx_report(self, workbook, data, records):
        # fetch wizard context values
        form = data.get('form') or {}
        date_from = form.get('date_from')
        date_to = form.get('date_to')
        company_id = form.get('company_id')
        driver_ids = form.get('driver_ids') or []

        sheet = workbook.add_worksheet("Trip Allowance")

        bold = workbook.add_format({'bold': True})
        title_fmt = workbook.add_format({'bold': True, 'align': 'center'})
        header_fmt = workbook.add_format({'bold': True, 'border': 1, 'align': 'center', 'valign': 'vcenter'})
        cell_fmt = workbook.add_format({'border': 1, 'valign': 'vcenter'})
        num_fmt = workbook.add_format({'border': 1, 'num_format': '#,##0.00', 'valign': 'vcenter'})
        int_fmt = workbook.add_format({'border': 1, 'num_format': '0', 'valign': 'vcenter'})

        sheet.set_column(0, 0, 12)  # Driver PIN
        sheet.set_column(1, 1, 30)  # Driver Name
        sheet.set_column(2, 2, 10)  # Mov.Qty
        sheet.set_column(3, 3, 10)  # Trip.Qty
        sheet.set_column(4, 4, 15)  # Distance(KM)
        sheet.set_column(5, 5, 18)  # Trip Allow.(TK)

        # Header / Title
        company = self.env['res.company'].browse(company_id).name if company_id else self.env.company.name
        title = f"{company}\nMonthly Trip Allowance Summary of Driver:{date_from} - {date_to}"
        sheet.merge_range(0, 0, 0, 5, title, title_fmt)

        # Table header
        row = 2
        headers = ['Driver PIN', 'Driver Name', 'Mov.Qty', 'Trip.Qty', 'Distance(KM)', 'Trip Allow.(TK)']
        for col, h in enumerate(headers):
            sheet.write(row, col, h, header_fmt)
        row += 1


        # domain = [('date', '>=', date_from), ('date', '<=', date_to)]
        # if company_id:
        #     domain += [('company_id', '=', company_id)]
        # if driver_ids:
        #     domain += [('driver_id', 'in', driver_ids)]
        #
        # Trip = self.env['fleet.trip']
        #
        # # Use read_group to aggregate by driver
        # grouped = Trip.read_group(domain, ['driver_id', 'distance_km', 'movement_qty', 'trip_qty', 'allowance_amount'], ['driver_id'], lazy=False)
        #
        # # If your model doesn't have movement_qty/trip_qty/allowance_amount, compute them manually:
        # # plain example below uses grouped values if present, else fallback to sums by searching.
        # total_mov = 0
        # total_trips = 0
        # total_distance = 0.0
        # total_allowance = 0.0
        #
        # for g in grouped:
        #     driver = g.get('driver_id') and self.env['fleet.driver'].browse(g['driver_id'][0]) or False
        #     driver_pin = driver.pin if driver and hasattr(driver, 'pin') else (driver.name if driver else 'N/A')
        #     driver_name = driver.name if driver else (g.get('driver_id') and g['driver_id'][1] or 'Unknown')
        #
        #     # aggregated fields from read_group will be keys like 'distance_km' or 'distance_km_sum' depending on server version
        #     # read_group returns aggregated values using the same field name (sum) on Odoo 13+, so we try several fallbacks:
        #     mov_qty = g.get('movement_qty') or g.get('movement_qty_sum') or 0
        #     trip_qty = g.get('trip_qty') or g.get('trip_qty_sum') or 0
        #     distance = g.get('distance_km') or g.get('distance_km_sum') or 0.0
        #     allowance = g.get('allowance_amount') or g.get('allowance_amount_sum') or 0.0
        #
        #     # If allowance not present, compute: e.g., allowance = distance * rate_per_km (change 10 to your rate)
        #     if allowance == 0:
        #         rate_per_km = 1.0
        #         allowance = (distance or 0.0) * rate_per_km
        #
        #     sheet.write(row, 0, str(getattr(driver, 'pin', '')), cell_fmt)
        #     sheet.write(row, 1, driver_name, cell_fmt)
        #     sheet.write_number(row, 2, int(mov_qty or 0), int_fmt)
        #     sheet.write_number(row, 3, int(trip_qty or 0), int_fmt)
        #     sheet.write_number(row, 4, float(distance or 0.0), num_fmt)
        #     sheet.write_number(row, 5, float(allowance or 0.0), num_fmt)
        #
        #     total_mov += int(mov_qty or 0)
        #     total_trips += int(trip_qty or 0)
        #     total_distance += float(distance or 0.0)
        #     total_allowance += float(allowance or 0.0)
        #
        #     row += 1
        #
        # # Grand Total row
        # sheet.write(row, 0, 'Grand Total', bold)
        # sheet.write_number(row, 2, total_mov, int_fmt)
        # sheet.write_number(row, 3, total_trips, int_fmt)
        # sheet.write_number(row, 4, total_distance, num_fmt)
        # sheet.write_number(row, 5, total_allowance, num_fmt)
