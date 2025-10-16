from odoo import models, fields
from datetime import datetime


class TripAllowanceXlsx(models.AbstractModel):
    # This _name MUST match the 'report_name' in the XML report action
    _name = 'report.fleet_trip.report_driver_trip_allowance_xlsx'
    _inherit = 'report.report_xlsx.abstract'

    def _get_trip_data(self, driver, date_from, date_to):
        """
        Fetches all finished trips for a specific driver within the date range.
        Note: date_from and date_to must be datetime.date objects when calling this method.
        """
        # date_from and date_to are now guaranteed to be datetime.date objects
        date_start = datetime.combine(date_from, datetime.min.time())
        date_end = datetime.combine(date_to, datetime.max.time())

        # Filter trips by driver, 'finished' state, and end time within the period
        trips = self.env['fleet.trip'].search([
            ('driver_id', '=', driver.id),
            ('state', '=', 'finished'),
            ('trip_end_time', '>=', date_start),
            ('trip_end_time', '<=', date_end),
        ], order='trip_end_time asc')

        return trips

    def _get_driver_rate(self):
        """Fetches the driver's per-KM compensation rate from system parameters."""
        get_param = self.env['ir.config_parameter'].sudo().get_param
        # Uses the parameter defined in your hr.employee logic
        driver_rate = float(get_param('fleet_trip.driver_per_km_compensation', 0.0))
        return driver_rate

    def generate_xlsx_report(self, workbook, data, drivers):
        """
        The main method to generate the report.
        """
        # --- FIX: Convert date strings from the wizard data dictionary to datetime.date objects ---
        date_from_str = data['date_from']
        date_to_str = data['date_to']

        # Use Odoo's fields utility to safely convert the string back to a date object
        date_from = fields.Date.from_string(date_from_str)
        date_to = fields.Date.from_string(date_to_str)

        driver_rate = self._get_driver_rate()  # Fetch the compensation rate once

        # --- Define Formats ---
        title_format = workbook.add_format({'bold': True, 'font_size': 14, 'align': 'center'})
        header_format = workbook.add_format(
            {'bold': True, 'bg_color': '#D3D3D3', 'border': 1, 'align': 'center', 'valign': 'vcenter',
             'text_wrap': True})
        data_format = workbook.add_format(
            {'font_size': 10, 'border': 1, 'align': 'left', 'valign': 'top', 'text_wrap': True})
        data_center_format = workbook.add_format(
            {'font_size': 10, 'border': 1, 'align': 'center', 'valign': 'top', 'text_wrap': True})
        data_float_format = workbook.add_format(
            {'font_size': 10, 'border': 1, 'align': 'right', 'num_format': '0.00', 'valign': 'top'})

        # Subtotal/Total formats
        subtotal_format = workbook.add_format(
            {'bold': True, 'border': 1, 'bg_color': '#F2F2F2', 'align': 'center', 'valign': 'vcenter'})
        subtotal_data_format = workbook.add_format(
            {'bold': True, 'border': 1, 'bg_color': '#F2F2F2', 'align': 'right', 'num_format': '#,##0.00',
             'valign': 'vcenter'})

        # --- Loop through each Driver (one sheet per driver) ---
        for driver in drivers:
            # Pass the corrected date objects to the helper method
            trips = self._get_trip_data(driver, date_from, date_to)

            if not trips:
                continue

            sheet_name = driver.name[:31].replace('/', '-')
            sheet = workbook.add_worksheet(sheet_name)
            sheet.set_default_row(18)

            # Set column widths
            sheet.set_column('A:A', 8)  # Movmnt
            sheet.set_column('B:C', 15)  # Dates & Time
            sheet.set_column('D:D', 10)  # Run time
            sheet.set_column('E:E', 12)  # Vehicle Reg
            sheet.set_column('F:F', 15)  # Route Name
            sheet.set_column('G:G', 45)  # Total Locations
            sheet.set_column('H:H', 8)  # Item Type
            sheet.set_column('I:K', 10)  # Quantities
            sheet.set_column('L:L', 12)  # Distance
            sheet.set_column('M:M', 12)  # Allowance

            # --- Title and Report Info ---
            sheet.merge_range('A1:M1', self.env.company.name or 'BRAC Dairy&Food Project', title_format)
            date_range_str = f"Driver Wise Trip Allowance Report from {date_from.strftime('%d.%m.%Y')} - {date_to.strftime('%d.%m.%Y')}"
            sheet.merge_range('A2:M2', date_range_str, title_format)

            r = 4
            sheet.write(r, 0, 'Driver Pin :', data_format)
            sheet.write(r, 1, driver.pin or '', data_center_format)
            sheet.write(r, 3, 'Driver Name :', data_format)
            sheet.merge_range(r, 4, r, 5, driver.name or '', data_center_format)
            sheet.write(r, 6, 'HOWLADER', data_center_format)

            # --- Table Headers (Row 6) ---
            row = 6
            col_headers = [
                'Movmnt', 'Out Date & Time', 'In Date & Time', 'Run time(Hrs)', 'Vehicle Reg', 'Route Name',
                'Total Locations', 'Item Type', 'Mov Qty', 'Trip Qty', 'Trip Qty', 'Distance(KM)', 'Trip Allo.(Tk)'
            ]
            for idx, header in enumerate(col_headers):
                sheet.write(row, idx, header, header_format)

            # --- Trip Data Rows ---
            row += 1
            driver_total_qty = 0
            driver_total_item_qty = 0
            driver_total_dist = 0
            driver_total_allowance = 0

            for trip in trips:
                distance = trip.distance_covered or trip.distance_covered_from_odometer
                trip_allowance = distance * driver_rate

                # 1. Movmnt (Trip ID)
                sheet.write(row, 0, trip.name or '', data_center_format)

                # 2. Out Date & Time
                out_time_str = trip.factory_gate_out_time.strftime(
                    '%d/%m/%Y\n%H.%M') if trip.factory_gate_out_time else ''
                sheet.write(row, 1, out_time_str, data_center_format)

                # 3. In Date & Time
                in_time_str = trip.trip_end_time.strftime('%d/%m/%Y\n%H.%M') if trip.trip_end_time else ''
                sheet.write(row, 2, in_time_str, data_center_format)

                # 4. Run time(Hrs) (Decimal hours)
                run_time_decimal = trip.trip_duration
                sheet.write(row, 3, f"{run_time_decimal:.2f}", data_float_format)

                # 5. Vehicle Reg
                vehicle_reg = trip.vehicle_id.license_plate if trip.vehicle_id else ''
                sheet.write(row, 4, vehicle_reg, data_center_format)

                # 6. Route Name
                route_names = ', '.join(trip.route_ids.mapped('route_name')) or ''
                sheet.write(row, 5, route_names, data_format)

                # 7. Total Locations
                locations = ' - '.join(trip.chilling_center_ids.mapped('name'))
                sheet.write(row, 6, locations, data_format)

                # 8. Item Type
                item_type = dict(trip._fields['item_type'].selection).get(trip.item_type, 'N/A')
                sheet.write(row, 7, item_type, data_center_format)

                # 9-10. Mov Qty/Trip Qty (Static 1.00 as per image/trip record)
                sheet.write(row, 8, 1.00, data_float_format)
                sheet.write(row, 9, 1.00, data_float_format)

                # 11. Trip Qty (Collected Item Quantity)
                sheet.write(row, 10, f"{trip.item_quantity:.2f}", data_float_format)

                # 12. Distance(KM)
                sheet.write(row, 11, f"{distance:.1f}", data_float_format)

                # 13. Trip Allo.(Tk)
                sheet.write(row, 12, f"{trip_allowance:.2f}", data_float_format)

                # Accumulate Totals
                driver_total_qty += 1
                driver_total_item_qty += trip.item_quantity
                driver_total_dist += distance
                driver_total_allowance += trip_allowance

                row += 1

            # --- Sub Total for the Driver (Merge A to H) ---
            subtotal_col_start = 0
            subtotal_col_end = 7
            sheet.merge_range(row, subtotal_col_start, row, subtotal_col_end, 'Sub Total', subtotal_format)

            # Write aggregated totals
            sheet.write(row, 8, driver_total_qty, subtotal_data_format)
            sheet.write(row, 9, driver_total_qty, subtotal_data_format)
            sheet.write(row, 10, f"{driver_total_item_qty:.2f}", subtotal_data_format)
            sheet.write(row, 11, f"{driver_total_dist:.1f}", subtotal_data_format)
            sheet.write(row, 12, f"{driver_total_allowance:.2f}", subtotal_data_format)

            row += 1

            # --- Grand Total for the Driver (Merge A to H) ---
            sheet.merge_range(row, subtotal_col_start, row, subtotal_col_end, 'Grand Total', subtotal_format)

            # Grand Total (same as subtotal as only one driver per sheet)
            sheet.write(row, 8, driver_total_qty, subtotal_data_format)
            sheet.write(row, 9, driver_total_qty, subtotal_data_format)
            sheet.write(row, 10, f"{driver_total_item_qty:.2f}", subtotal_data_format)
            sheet.write(row, 11, f"{driver_total_dist:.1f}", subtotal_data_format)
            sheet.write(row, 12, f"{driver_total_allowance:.2f}", subtotal_data_format)

            row += 2
