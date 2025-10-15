
from odoo import models, _
from datetime import datetime
from collections import defaultdict

class FleetVehicleFuelXlsx(models.AbstractModel):
    _name = "report.fleet_management.fleet_vehicle_report_xlsx"
    _inherit = "report.report_xlsx.abstract"
    _description = "Fuel Consumption & Balance XLSX Report"

    def generate_xlsx_report(self, workbook, data, wizard):
        # wizard can be recordset or transient depending on how called
        if isinstance(wizard, int):
            wizard = self.env['vehicle.consume.balance.report.wizard'].browse(wizard)
        if hasattr(wizard, 'ids') and len(wizard.ids) == 1:
            wiz = wizard
            wiz = self.env['vehicle.consume.balance.report.wizard'].browse(data.get('wizard_id')) if data else wizard

        if not wiz:
            raise ValueError("Wizard not found for report generation.")

        # Get fuel consumption data from wizard
        fuel_consumptions = data.get('fuel_consumptions', [])
        if not fuel_consumptions:
            # Fallback to searching if no data provided
            fuel_consumptions = wiz.get_fuel_consumption_data().ids
        else:
            fuel_consumptions = self.env['fuel.consumption'].browse(fuel_consumptions)

        # find fuel model (same fallback as wizard)
        if 'fuel.consumption' in self.env:
            FuelConsumption = self.env['fuel.consumption']
        else:
            raise models.UserError(_("Fuel log model not found. Expected 'fleet.vehicle.log'."))

        # build domain
        # domain = [
        #     ('date', '>=', wiz.date_from),
        #     ('date', '<=', wiz.date_to),
        # ]
        domain = []
        if data.get('date_from'):
            domain.append(('create_date', '>=', data['date_from']))
        if data.get('date_to'):
            domain.append(('create_date', '<=', data['date_to']))
        if wiz.driver_id:
            domain.append(('driver_id', '=', wiz.driver_id.id))
        if wiz.vehicle_id:
            domain.append(('vehicle_id', '=', wiz.vehicle_id.id))

        # Use fuel consumption data directly
        logs = fuel_consumptions

        sheet = workbook.add_worksheet("Fuel Consumption")
        # formats
        title_fmt = workbook.add_format({'bold': True, 'align': 'center', 'font_size': 12, 'bg_color': 'cyan'})
        header_fmt = workbook.add_format({'bold': True, 'border': 1, 'align': 'center'})
        center_fmt = workbook.add_format({'border': 1, 'align': 'center'})
        number_fmt = workbook.add_format({'border': 1, 'align': 'right', 'num_format': '#,##0.00'})
        text_fmt = workbook.add_format({'border': 1, 'align': 'left'})

        # Title and header rows
        company_title = "BRAC Dairy&Food Project"
        report_title = "Vehicle Fuel Consumption And Balance Report"

        # Column headings (matching screenshot)
        headers = [
            "MvmtId", "Out Date", "In Date", "Driver Name", "Vehicle Id",
            "General KPL", "Dhaka KPL", "Route Name", "KPL Type", "Distance (KM)",
            "Mov Qty", "Trip Qty", "Run Fuel Consm(Ltr)", "Ac Fuel Consm(Ltr)",
            "Tot Fuel Consm(Ltr)", "Credit Fuel Taken(Ltr)", "Cash Fuel Taken(Ltr)",
            "Total Taken Fuel(Ltr)", "Total Taken Fuel(Tk)", "Fuel Balance(Ltr)"
        ]

        # merge top rows for title
        sheet.merge_range(0, 0, 0, len(headers), company_title, title_fmt)
        sheet.merge_range(1, 0, 1, len(headers), report_title, title_fmt)

        start_row = 3
        for col, h in enumerate(headers):
            sheet.write(start_row, col, h, header_fmt)
            sheet.set_column(col, col, 14)

        # Fill rows
        row = start_row + 1
        for log in logs:
            # Map fields from fuel.consumption model to report columns
            mvmt_id = log.name or str(log.id) or ''
            # For fuel.consumption, we don't have out_date/in_date directly
            # Use trip start/end times if available
            out_date = None
            in_date = None
            if log.trip_id:
                out_date = log.trip_id.trip_start_time
                in_date = log.trip_id.trip_end_time
            driver_name = log.driver_id.name if log.driver_id else ''
            vehicle_ref = log.vehicle_id.vehicle_code if log.vehicle_id.vehicle_code else (log.vehicle_id.license_plate if log.vehicle_id.license_plate else log.vehicle_id.name)
            general_kpl = log.vehicle_id.general_kpl if log.vehicle_id else 0.0
            dhaka_kpl = log.vehicle_id.dhaka_kpl if log.vehicle_id else 0.0
            route_name = log.trip_id.subroute_id.route_name if log.trip_id and log.trip_id.subroute_id else ''
            kpl_type = ''  # Not available in fuel.consumption
            distance = log.distance_covered or 0.0
            mov_qty = 0.0  # Not available in fuel.consumption

            trip_qty = len(log.vehicle_id.trip_ids) if log.vehicle_id else 0.0
            run_fuel = log.run_fuel_cons or 0.0
            ac_fuel = log.ac_fuel_cons or 0.0
            tot_fuel = log.total_fuel_cons or 0.0
            credit_taken = log.credit_fuel_taken or 0.0
            cash_taken = log.cash_fuel_taken or 0.0
            total_taken = log.total_fuel_taken or 0.0
            total_taken_tk = log.total_fuel_taken_tk or 0.0
            balance = log.fuel_balance or 0.0

            sheet.write(row, 0, mvmt_id, text_fmt)
            sheet.write(row, 1, out_date.strftime('%d/%m/%Y') if out_date else '', center_fmt)
            sheet.write(row, 2, in_date.strftime('%d/%m/%Y') if in_date else '', center_fmt)
            sheet.write(row, 3, driver_name, text_fmt)
            sheet.write(row, 4, vehicle_ref, text_fmt)
            sheet.write_number(row, 5, general_kpl or 0.0, number_fmt)
            sheet.write_number(row, 6, dhaka_kpl or 0.0, number_fmt)
            sheet.write(row, 7, route_name or '', text_fmt)
            sheet.write(row, 8, kpl_type or '', center_fmt)
            sheet.write_number(row, 9, distance or 0.0, number_fmt)
            sheet.write_number(row, 10, mov_qty or 0.0, number_fmt)
            sheet.write_number(row, 11, trip_qty or 0.0, number_fmt)
            sheet.write_number(row, 12, run_fuel or 0.0, number_fmt)
            sheet.write_number(row, 13, ac_fuel or 0.0, number_fmt)
            sheet.write_number(row, 14, tot_fuel or 0.0, number_fmt)
            sheet.write_number(row, 15, credit_taken or 0.0, number_fmt)
            sheet.write_number(row, 16, cash_taken or 0.0, number_fmt)
            sheet.write_number(row, 17, total_taken or 0.0, number_fmt)
            sheet.write_number(row, 18, total_taken_tk or 0.0, number_fmt)
            sheet.write_number(row, 19, balance or 0.0, number_fmt)

        # add signatures area at the bottom (3 rows after data)
        sig_row = row + 2
        sheet.merge_range(sig_row, 0, sig_row, 3, "Prepared By", text_fmt)
        sheet.merge_range(sig_row, 4, sig_row, 7, "Asst/ Dy.Manager, Dist./Transport", text_fmt)
        sheet.merge_range(sig_row, 8, sig_row, 11, "Manager, Transport", text_fmt)
        sheet.merge_range(sig_row, 12, sig_row, 15, "GM-Factory", text_fmt)
