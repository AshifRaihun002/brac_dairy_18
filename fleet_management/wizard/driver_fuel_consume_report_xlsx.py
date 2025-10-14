from odoo import models, _
from datetime import datetime
from collections import defaultdict

class FleetDriverFuelXlsx(models.AbstractModel):
    _name = "report.fleet_management.fleet_driver_report_xlsx"
    _inherit = "report.report_xlsx.abstract"
    _description = "Driver Fuel Consumption XLSX Report"

    def generate_xlsx_report(self, workbook, data, wizard):
        # Handle wizard
        if isinstance(wizard, int):
            wizard = self.env['vehicle.consume.balance.report.wizard'].browse(wizard)
        if hasattr(wizard, 'ids') and len(wizard.ids) == 1:
            wiz = wizard
            wiz = self.env['vehicle.consume.balance.report.wizard'].browse(data.get('wizard_id')) if data else wizard

        if not wiz:
            raise ValueError("Wizard not found for report generation.")

        # Fetch fuel consumption data
        fuel_consumptions = data.get('fuel_consumptions', [])
        if not fuel_consumptions:
            fuel_consumptions = wiz.get_fuel_consumption_data()
        else:
            fuel_consumptions = self.env['fuel.consumption'].browse(fuel_consumptions)

        # Remove duplicates
        unique_logs = {}
        for log in fuel_consumptions:
            if log.id not in unique_logs:
                unique_logs[log.id] = log
        fuel_consumptions = list(unique_logs.values())

        # Group by driver
        driver_data = defaultdict(lambda: {'name': '', 'details': []})
        for log in fuel_consumptions:
            driver = log.driver_id
            driver_data[driver.id]['name'] = driver.name if driver else "Unknown"
            driver_data[driver.id]['details'].append(log)

        # Deduplicate logs inside each driver
        for driver_id, info in driver_data.items():
            seen_log_ids = set()
            unique_details = []
            for log in info['details']:
                if log.id not in seen_log_ids:
                    unique_details.append(log)
                    seen_log_ids.add(log.id)
            driver_data[driver_id]['details'] = unique_details

        # Create worksheet
        sheet = workbook.add_worksheet("Driver Fuel Consumption")

        # Formats
        title_fmt = workbook.add_format({
            'bold': True, 'align': 'center', 'font_size': 14, 'valign': 'vcenter',
            'bg_color': '#4472C4', 'font_color': 'white', 'border': 1
        })
        header_fmt = workbook.add_format({
            'bold': True, 'border': 1, 'align': 'center', 'valign': 'vcenter',
            'bg_color': '#D9E1F2', 'text_wrap': True
        })
        center_fmt = workbook.add_format({'border': 1, 'align': 'center', 'valign': 'vcenter'})
        text_fmt = workbook.add_format({'border': 1, 'align': 'left', 'valign': 'vcenter'})
        number_fmt = workbook.add_format({
            'border': 1, 'align': 'right', 'valign': 'vcenter', 'num_format': '#,##0.00'
        })
        total_fmt = workbook.add_format({
            'bold': True, 'border': 1, 'align': 'right', 'valign': 'vcenter',
            'bg_color': '#F2F2F2', 'num_format': '#,##0.00'
        })

        # === Titles ===
        sheet.merge_range('A1:U1', "BRAC Dairy & Food Project", title_fmt)
        sheet.merge_range('A2:U2', "Driver/Vehicle Fuel Consumption And Balance Report", title_fmt)

        # Date range
        date_range = ""
        if data.get('date_from') and data.get('date_to'):
            date_range = f"From {data['date_from']} To {data['date_to']}"
        elif data.get('date_from'):
            date_range = f"From {data['date_from']}"
        elif data.get('date_to'):
            date_range = f"Up to {data['date_to']}"
        if date_range:
            sheet.merge_range('A3:U3', date_range, center_fmt)

        # Headers
        headers = [
            "Movement ID", "Out Date", "In Date", "Driver Name", "Vehicle ID",
            "General KPL", "Dhaka KPL", "Route Name", "KPL Type",
            "Distance (KM)", "Movement Qty", "Trip Qty",
            "Run Fuel Cons (Ltr)", "AC Fuel Cons (Ltr)", "Total Fuel Cons (Ltr)",
            "Credit Fuel (Ltr)", "Cash Fuel (Ltr)", "Total Taken (Ltr)",
            "Total Taken (Tk)", "Fuel Balance (Ltr)",
            "Total Trips"  # <-- New column for total trips per driver
        ]
        sheet.set_row(4, 29)
        for col, h in enumerate(headers):
            sheet.write(4, col, h, header_fmt)
            sheet.set_column(col, col, 14)

        # Data rows
        row = 5
        grand_totals = defaultdict(float)

        for driver_id, info in driver_data.items():
            driver_name = info['name']
            details = info['details']

            # Calculate totals for this driver
            totals = defaultdict(float)
            totals['trip_qty'] = 0  # Total Trips

            # Driver header row
            sheet.merge_range(row, 0, row, len(headers) - 1, f"Driver: {driver_name}", total_fmt)
            row += 1

            for log in details:
                mvmt_id = log.name or ''
                out_date = log.trip_id.trip_start_time.strftime('%d/%m/%Y') if log.trip_id and log.trip_id.trip_start_time else ''
                in_date = log.trip_id.trip_end_time.strftime('%d/%m/%Y') if log.trip_id and log.trip_id.trip_end_time else ''
                vehicle_id = log.vehicle_id.vehicle_code or log.vehicle_id.license_plate or ''
                general_kpl = getattr(log.vehicle_id, 'general_kpl', 0.0)
                dhaka_kpl = getattr(log.vehicle_id, 'dhaka_kpl', 0.0)
                route_name = getattr(log.trip_id.subroute_id, 'route_name', '') if log.trip_id and log.trip_id.subroute_id else ''
                kpl_type = getattr(log, 'kpl_type', '') or ''
                distance = getattr(log, 'distance_covered', 0.0)
                mov_qty = getattr(log, 'movement_qty', 0.0)
                run_fuel = getattr(log, 'run_fuel_cons', 0.0)
                ac_fuel = getattr(log, 'ac_fuel_cons', 0.0)
                tot_fuel = getattr(log, 'total_fuel_cons', 0.0)
                credit_taken = getattr(log, 'credit_fuel_taken', 0.0)
                cash_taken = getattr(log, 'cash_fuel_taken', 0.0)
                total_taken = getattr(log, 'total_fuel_taken', 0.0)
                total_taken_tk = getattr(log, 'total_fuel_taken_tk', 0.0)
                balance = getattr(log, 'fuel_balance', 0.0)

                # Write row
                row_values = [
                    mvmt_id, out_date, in_date, driver_name, vehicle_id,
                    general_kpl, dhaka_kpl, route_name, kpl_type,
                    distance, mov_qty, 1,  # Each row counts as 1 trip
                    run_fuel, ac_fuel, tot_fuel,
                    credit_taken, cash_taken, total_taken, total_taken_tk, balance,
                    0  # Placeholder for total trips per driver (will use driver total row)
                ]

                for col, val in enumerate(row_values):
                    fmt = number_fmt if isinstance(val, (int, float)) else text_fmt
                    sheet.write(row, col, val, fmt)
                row += 1

                # Add to driver totals
                totals['distance'] += distance
                totals['run_fuel'] += run_fuel
                totals['ac_fuel'] += ac_fuel
                totals['tot_fuel'] += tot_fuel
                totals['credit_taken'] += credit_taken
                totals['cash_taken'] += cash_taken
                totals['total_taken'] += total_taken
                totals['total_taken_tk'] += total_taken_tk
                totals['balance'] += balance
                totals['trip_qty'] += 1  # <-- Count each fuel log as one trip

            # Driver total row
            sheet.write(row, 0, "Driver Total", header_fmt)
            sheet.write_number(row, 9, totals['distance'], total_fmt)
            sheet.write_number(row, 12, totals['run_fuel'], total_fmt)
            sheet.write_number(row, 13, totals['ac_fuel'], total_fmt)
            sheet.write_number(row, 14, totals['tot_fuel'], total_fmt)
            sheet.write_number(row, 15, totals['credit_taken'], total_fmt)
            sheet.write_number(row, 16, totals['cash_taken'], total_fmt)
            sheet.write_number(row, 17, totals['total_taken'], total_fmt)
            sheet.write_number(row, 18, totals['total_taken_tk'], total_fmt)
            sheet.write_number(row, 19, totals['balance'], total_fmt)
            sheet.write_number(row, 20, totals['trip_qty'], total_fmt)  # Correct total trips
            row += 2

            # Update grand totals
            for k in totals:
                grand_totals[k] += totals[k]

