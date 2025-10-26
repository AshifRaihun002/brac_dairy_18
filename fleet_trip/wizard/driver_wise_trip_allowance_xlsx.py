from odoo import models, fields
from datetime import datetime


class TripAllowanceXlsx(models.AbstractModel):
    _name = 'report.fleet_trip.report_driver_trip_allowance_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Driver Trip Allowance XLSX Report'

    # -------------------------------------------------------------------------
    # Helper Methods
    # -------------------------------------------------------------------------
    def _get_trip_data(self, driver, date_from, date_to, company_id):
        """Fetch all trips for a specific driver within the given date range."""
        date_start = datetime.combine(date_from, datetime.min.time())
        date_end = datetime.combine(date_to, datetime.max.time())

        trips = self.env['fleet.trip'].search([
            ('driver_id', '=', driver.id),
            ('trip_end_time', '>=', date_start),
            ('trip_end_time', '<=', date_end),
            ('company_id', '=', company_id.id if company_id else self.env.company.id),
        ], order='trip_end_time asc')

        return trips

    def _get_driver_rate(self):
        """Fetch the driver's per-KM compensation rate from system parameters."""
        driver_rate = float(
            self.env['ir.config_parameter'].sudo().get_param(
                'fleet_trip.driver_per_km_compensation', 0.0
            )
        )
        return driver_rate

    # -------------------------------------------------------------------------
    # XLSX Report Generator
    # -------------------------------------------------------------------------
    def generate_xlsx_report(self, workbook, data, wizard):
        """
        Generates Driver Wise Trip Allowance Report (XLSX)
        """
        date_from = fields.Date.from_string(data['date_from'])
        date_to = fields.Date.from_string(data['date_to'])
        driver_rate = self._get_driver_rate()

        # ---------------------------------------------------------------------
        # Excel Formatting
        # ---------------------------------------------------------------------
        title_format = workbook.add_format({'bold': True, 'font_size': 14, 'align': 'center'})
        header_format = workbook.add_format({
            'bold': True, 'bg_color': '#D3D3D3', 'border': 1,
            'align': 'center', 'valign': 'vcenter', 'text_wrap': True
        })
        data_format = workbook.add_format({'font_size': 10, 'border': 1,
                                           'align': 'left', 'valign': 'top', 'text_wrap': True})
        data_center_format = workbook.add_format({'font_size': 10, 'border': 1,
                                                  'align': 'center', 'valign': 'top', 'text_wrap': True})
        data_float_format = workbook.add_format({'font_size': 10, 'border': 1,
                                                 'align': 'right', 'num_format': '0.00', 'valign': 'top'})
        subtotal_format = workbook.add_format({'bold': True, 'border': 1,
                                               'bg_color': '#F2F2F2', 'align': 'center', 'valign': 'vcenter'})
        subtotal_data_format = workbook.add_format({'bold': True, 'border': 1,
                                                    'bg_color': '#F2F2F2', 'align': 'right',
                                                    'num_format': '#,##0.00', 'valign': 'vcenter'})

        # ---------------------------------------------------------------------
        # Driver Selection
        # ---------------------------------------------------------------------
        if not wizard.driver_ids:
            drivers = self.env['hr.employee'].sudo().search([
                ('is_driver_helper', '=', True),
                ('driver_status', '=', 'available'),
                ('driver_designation', '=', 'driver'),
                ('company_id', '=', wizard.company_id.id if wizard.company_id else self.env.company.id),
            ])
        else:
            drivers = wizard.driver_ids

        # ---------------------------------------------------------------------
        # Worksheet Generation (Per Driver)
        # ---------------------------------------------------------------------
        for driver in drivers:
            trips = self._get_trip_data(driver, date_from, date_to, wizard.company_id)
            if not trips:
                continue

            sheet_name = driver.name[:31].replace('/', '-')
            sheet = workbook.add_worksheet(sheet_name)
            sheet.set_default_row(18)

            # Column widths
            sheet.set_column('A:A', 8)
            sheet.set_column('B:C', 15)
            sheet.set_column('D:D', 10)
            sheet.set_column('E:E', 12)
            sheet.set_column('F:F', 15)
            sheet.set_column('G:G', 45)
            sheet.set_column('H:H', 8)
            sheet.set_column('I:K', 10)
            sheet.set_column('L:M', 12)

            # -----------------------------------------------------------------
            # Title Section
            # -----------------------------------------------------------------
            sheet.merge_range('A1:M1', self.env.company.name or 'BRAC Dairy & Food Project', title_format)
            date_range_str = f"Driver Wise Trip Allowance Report from {date_from.strftime('%d.%m.%Y')} - {date_to.strftime('%d.%m.%Y')}"
            sheet.merge_range('A2:M2', date_range_str, title_format)

            r = 4
            sheet.write(r, 0, 'Driver Pin :', data_format)
            sheet.write(r, 1, driver.pin or '', data_center_format)
            sheet.write(r, 3, 'Driver Name :', data_format)
            sheet.merge_range(r, 4, r, 5, driver.name or '', data_center_format)
            sheet.write(r, 6, driver.company_id.name or '', data_center_format)

            # -----------------------------------------------------------------
            # Table Headers
            # -----------------------------------------------------------------
            row = 6
            sheet.set_row(row, 29)
            headers = [
                'Movmnt', 'Out Date & Time', 'In Date & Time', 'Run time(Hrs)',
                'Vehicle Reg', 'Route Name', 'Total Locations', 'Item Type',
                'Mov Qty', 'Trip Qty', 'Trip Qty', 'Distance(KM)', 'Trip Allo.(Tk)'
            ]
            for idx, header in enumerate(headers):
                sheet.write(row, idx, header, header_format)

            # -----------------------------------------------------------------
            # Data Rows
            # -----------------------------------------------------------------
            row += 1
            total_qty = total_item_qty = total_dist = total_allowance = 0.0

            for trip in trips:
                distance = trip.distance_covered or trip.distance_covered_from_odometer or 0.0
                trip_allowance = distance * driver_rate

                # Route Names
                route_names = ', '.join([r.route_name or '' for r in trip.route_ids]) or ''

                # Total Locations
                total_locations = ' - '.join([
                    cc.name for r in trip.route_ids for cc in r.chilling_center_ids if cc.name
                ]) or ''

                # Fallback: use start/end points if no chilling centers
                if not total_locations:
                    for route in trip.route_ids:
                        parts = [
                            route.start_location_id.name if route.start_location_id else '',
                            *[cc.name for cc in route.chilling_center_ids],
                            route.end_location_id.name if route.end_location_id else '',
                        ]
                        total_locations = ' - '.join(filter(None, parts))

                # Write Trip Row
                sheet.write(row, 0, trip.name or '', data_center_format)
                sheet.write(row, 1, trip.factory_gate_out_time.strftime('%d/%m/%Y\n%H.%M') if trip.factory_gate_out_time else '', data_center_format)
                sheet.write(row, 2, trip.trip_end_time.strftime('%d/%m/%Y\n%H.%M') if trip.trip_end_time else '', data_center_format)
                sheet.write(row, 3, f"{trip.trip_duration:.2f}" if trip.trip_duration else '', data_float_format)
                sheet.write(row, 4, trip.vehicle_id.license_plate or '', data_center_format)
                sheet.write(row, 5, route_names, data_format)
                sheet.write(row, 6, total_locations, data_format)
                item_type = dict(trip._fields['item_type'].selection).get(trip.item_type, 'N/A')
                sheet.write(row, 7, item_type, data_center_format)
                sheet.write(row, 8, 1.00, data_float_format)
                sheet.write(row, 9, 1.00, data_float_format)
                sheet.write(row, 10, f"{trip.item_quantity:.2f}", data_float_format)
                sheet.write(row, 11, f"{distance:.1f}", data_float_format)
                sheet.write(row, 12, f"{trip_allowance:.2f}", data_float_format)

                # Totals
                total_qty += 1
                total_item_qty += trip.item_quantity
                total_dist += distance
                total_allowance += trip_allowance
                sheet.set_row(row, 29)
                row += 1

            # -----------------------------------------------------------------
            # Subtotal & Grand Total
            # -----------------------------------------------------------------
            sheet.merge_range(row, 0, row, 7, 'Sub Total', subtotal_format)
            sheet.write(row, 8, total_qty, subtotal_data_format)
            sheet.write(row, 9, total_qty, subtotal_data_format)
            sheet.write(row, 10, f"{total_item_qty:.2f}", subtotal_data_format)
            sheet.write(row, 11, f"{total_dist:.1f}", subtotal_data_format)
            sheet.write(row, 12, f"{total_allowance:.2f}", subtotal_data_format)

            row += 1
            sheet.merge_range(row, 0, row, 7, 'Grand Total', subtotal_format)
            sheet.write(row, 8, total_qty, subtotal_data_format)
            sheet.write(row, 9, total_qty, subtotal_data_format)
            sheet.write(row, 10, f"{total_item_qty:.2f}", subtotal_data_format)
            sheet.write(row, 11, f"{total_dist:.1f}", subtotal_data_format)
            sheet.write(row, 12, f"{total_allowance:.2f}", subtotal_data_format)
            row += 2
