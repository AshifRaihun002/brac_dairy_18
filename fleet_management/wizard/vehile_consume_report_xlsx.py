from odoo import models, _
from datetime import datetime

class FleetVehicleFuelXlsx(models.AbstractModel):
    _name = "report.fleet_management.fleet_vehicle_report_xlsx"
    _inherit = "report.report_xlsx.abstract"
    _description = "Fuel Consumption & Balance XLSX Report"

    def generate_xlsx_report(self, workbook, data, wizard):
        """Generates the XLSX report for vehicle fuel consumption."""
        if isinstance(wizard, int):
            wizard = self.env['vehicle.consume.balance.report.wizard'].browse(wizard)

        wiz = wizard
        if data and data.get('options') and data['options'].get('wizard_id'):
            wiz = self.env['vehicle.consume.balance.report.wizard'].browse(data['options']['wizard_id'])

        if not wiz:
            raise ValueError("Wizard not found for report generation.")

        # Fetch records from wizard helper
        logs = wiz.get_fuel_consumption_data()

        # Create sheet
        sheet = workbook.add_worksheet("Fuel Consumption")

        # Formats
        title_fmt = workbook.add_format({'bold': True, 'align': 'center', 'font_size': 12, 'bg_color': 'cyan'})
        header_fmt = workbook.add_format({'bold': True, 'border': 1, 'align': 'center'})
        center_fmt = workbook.add_format({'border': 1, 'align': 'center'})
        number_fmt = workbook.add_format({'border': 1, 'align': 'right', 'num_format': '#,##0.00'})
        text_fmt = workbook.add_format({'border': 1, 'align': 'left'})

        # Titles
        company_title = "BRAC Dairy & Food Project"
        date_range = f"({wiz.date_from or ''} to {wiz.date_to or ''})"
        report_title = f"Vehicle Fuel Consumption And Balance Report {date_range}"

        headers = [
            "Sl", "MvmtId", "Out Date", "In Date", "Driver Name", "Vehicle Id",
            "General KPL", "Dhaka KPL", "Route Name", "KPL Type", "Distance (KM)",
            "Mov Qty", "Trip Qty", "Run Fuel Consm(Ltr)", "Ac Fuel Consm(Ltr)",
            "Tot Fuel Consm(Ltr)", "Credit Fuel Taken(Ltr)", "Cash Fuel Taken(Ltr)",
            "Total Taken Fuel(Ltr)", "Total Taken Fuel(Tk)", "Fuel Balance(Ltr)"
        ]

        # Merge top rows for title
        sheet.merge_range(0, 0, 0, len(headers)-1, company_title, title_fmt)
        sheet.merge_range(1, 0, 1, len(headers)-1, report_title, title_fmt)

        start_row = 3
        for col, h in enumerate(headers):
            sheet.write(start_row, col, h, header_fmt)
            sheet.set_column(col, col, 14)

        # Data rows
        row = start_row + 1
        sl_no = 1
        for log in logs:
            mvmt_id = log.name or str(log.id) or ''
            out_date = log.trip_id.trip_start_time if log.trip_id else None
            in_date = log.trip_id.trip_end_time if log.trip_id else None
            driver_name = log.driver_id.name or ''
            vehicle_ref = (
                log.vehicle_id.vehicle_code
                or log.vehicle_id.license_plate
                or log.vehicle_id.name
                or ''
            )
            general_kpl = log.vehicle_id.general_kpl if log.vehicle_id else 0.0
            dhaka_kpl = log.vehicle_id.dhaka_kpl if log.vehicle_id else 0.0
            route_name = log.trip_id.subroute_id.route_name if log.trip_id and log.trip_id.subroute_id else ''
            distance = log.distance_covered or 0.0
            trip_qty = len(log.vehicle_id.trip_ids) if log.vehicle_id else 0.0

            sheet.write(row, 0, int(sl_no), center_fmt)  # ✅ show 1 instead of 1.0
            sheet.write(row, 1, mvmt_id, text_fmt)
            sheet.write(row, 2, out_date.strftime('%d/%m/%Y') if out_date else '', center_fmt)
            sheet.write(row, 3, in_date.strftime('%d/%m/%Y') if in_date else '', center_fmt)
            sheet.write(row, 4, driver_name, text_fmt)
            sheet.write(row, 5, vehicle_ref, text_fmt)
            sheet.write_number(row, 6, general_kpl, number_fmt)
            sheet.write_number(row, 7, dhaka_kpl, number_fmt)
            sheet.write(row, 8, route_name, text_fmt)
            sheet.write(row, 9, '', center_fmt)
            sheet.write_number(row, 10, distance, number_fmt)
            sheet.write_number(row, 11, 0.0, number_fmt)
            sheet.write_number(row, 12, trip_qty, number_fmt)
            sheet.write_number(row, 13, log.run_fuel_cons or 0.0, number_fmt)
            sheet.write_number(row, 14, log.ac_fuel_cons or 0.0, number_fmt)
            sheet.write_number(row, 15, log.total_fuel_cons or 0.0, number_fmt)
            sheet.write_number(row, 16, log.credit_fuel_taken or 0.0, number_fmt)
            sheet.write_number(row, 17, log.cash_fuel_taken or 0.0, number_fmt)
            sheet.write_number(row, 18, log.total_fuel_taken or 0.0, number_fmt)
            sheet.write_number(row, 19, log.total_fuel_taken_tk or 0.0, number_fmt)
            sheet.write_number(row, 20, log.fuel_balance or 0.0, number_fmt)

            sl_no += 1
            row += 1
        
        # Add grand total row
        if logs:
            # Calculate totals
            totals = [0.0] * 21  # Initialize totals for all columns
            for log in logs:
                # Only sum numeric columns (indices 6-20)
                totals[6] += log.vehicle_id.general_kpl if log.vehicle_id else 0.0
                totals[7] += log.vehicle_id.dhaka_kpl if log.vehicle_id else 0.0
                totals[10] += log.distance_covered or 0.0
                # Skip 11 (Mov Qty) as it's not being used
                totals[12] += len(log.vehicle_id.trip_ids) if log.vehicle_id else 0.0
                totals[13] += log.run_fuel_cons or 0.0
                totals[14] += log.ac_fuel_cons or 0.0
                totals[15] += log.total_fuel_cons or 0.0
                totals[16] += log.credit_fuel_taken or 0.0
                totals[17] += log.cash_fuel_taken or 0.0
                totals[18] += log.total_fuel_taken or 0.0
                totals[19] += log.total_fuel_taken_tk or 0.0
                totals[20] += log.fuel_balance or 0.0
            
            # Write total row
            total_fmt = workbook.add_format({'bold': True, 'border': 1, 'bg_color': '#D9EAD3'})  # Light green background
            sheet.write(row, 0, 'Grand Total', total_fmt)
            sheet.merge_range(row, 1, row, 5, '', total_fmt)  # Merge non-numeric columns
            
            # Write numeric columns with totals
            for col in range(6, 21):
                if col in [6, 7]:  # Average KPL columns
                    avg = totals[col] / len(logs) if logs else 0
                    sheet.write_number(row, col, avg, number_fmt)
                else:
                    sheet.write_number(row, col, totals[col], number_fmt)

        # Signature area
        sig_row = row + 2
        sheet.merge_range(sig_row, 0, sig_row, 3, "Prepared By", text_fmt)
        sheet.merge_range(sig_row, 4, sig_row, 7, "Asst/ Dy.Manager, Dist./Transport", text_fmt)
        sheet.merge_range(sig_row, 8, sig_row, 11, "Manager, Transport", text_fmt)
        sheet.merge_range(sig_row, 12, sig_row, 15, "GM-Factory", text_fmt)
