
from odoo import models, _
from datetime import datetime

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
        else:
            wiz = self.env['vehicle.consume.balance.report.wizard'].browse(data.get('wizard_id')) if data else wizard

        if not wiz:
            raise ValueError("Wizard not found for report generation.")

        # find fuel model (same fallback as wizard)
        if 'fleet.vehicle.log' in self.env:
            FuelLog = self.env['fleet.vehicle.log']
        elif 'fleet.vehicle.log' in self.env:
            FuelLog = self.env['fleet.vehicle.log']
        else:
            raise models.UserError(_("Fuel log model not found. Expected 'fleet.vehicle.log'."))

        # build domain
        # domain = [
        #     ('date', '>=', wiz.date_from),
        #     ('date', '<=', wiz.date_to),
        # ]
        domain = []
        if data.get('date_from'):
            domain.append(('timestamp', '>=', data['date_from']))
        if data.get('date_to'):
            domain.append(('timestamp', '<=', data['date_to']))

        if wiz.driver_id:
            domain.append(('vehicle_id.driver_id', '=', wiz.driver_id.id))
        if wiz.vehicle_id:
            domain.append(('vehicle_id', '=', wiz.vehicle_id.id))

        logs = FuelLog.search(domain, order='timestamp asc')

        sheet = workbook.add_worksheet("Fuel Consumption")
        # formats
        title_fmt = workbook.add_format({'bold': True, 'align': 'center', 'font_size': 12, 'bg_color': 'cyan'})
        header_fmt = workbook.add_format({'bold': True, 'border': 1, 'align': 'center'})
        text_fmt = workbook.add_format({'border': 1, 'align': 'left'})
        center_fmt = workbook.add_format({'border': 1, 'align': 'center'})
        number_fmt = workbook.add_format({'border': 1, 'align': 'right', 'num_format': '#,##0.00'})

        # Title and header rows
        company_title = "BRAC Dairy&Food Project"
        report_title = "Driver/Vehicle Fuel Consumption And Balance Report"
        # merge top rows for title
        sheet.merge_range(0, 0, 0, 11, company_title, title_fmt)
        sheet.merge_range(1, 0, 1, 11, report_title, title_fmt)

        # Column headings (matching screenshot)
        headers = [
            "MvmtId", "Out Date", "In Date", "Driver Name", "Vehicle Id",
            "General KPL", "Dhaka KPL", "Route Name", "KPL Type", "Distance (KM)",
            "Mov Qty", "Trip Qty", "Run Fuel Consm(Ltr)", "Ac Fuel Consm(Ltr)",
            "Tot Fuel Consm(Ltr)", "Credit Fuel Taken(Ltr)", "Cash Fuel Taken(Ltr)",
            "Total Taken Fuel(Ltr)", "Total Taken Fuel(Tk)", "Fuel Balance(Ltr)"
        ]
        start_row = 3
        for col, h in enumerate(headers):
            sheet.write(start_row, col, h, header_fmt)
            # set some column widths to look nice
            sheet.set_column(col, col, 14)

        # Fill rows
        row = start_row + 1
        for log in logs:
            # needed safe attribute access — field names assumed (adjust if your model uses other names)
            mvmt_id = getattr(log, 'move_id', None) or getattr(log, 'movement_id', None) or (log.id and str(log.id)) or ''
            out_date = log.get('out_date', False) if isinstance(log, dict) else getattr(log, 'out_date', False)
            in_date = log.get('in_date', False) if isinstance(log, dict) else getattr(log, 'in_date', False)
            driver_name = getattr(log, 'driver_id', False) and getattr(log.driver_id, 'name', '') or ''
            vehicle_ref = getattr(log, 'vehicle_id', False) and (getattr(log.vehicle_id,'vehicle_code', False) or getattr(log.vehicle_id,'license_plate', '') or log.vehicle_id.name) or ''
            general_kpl = log.vehicle_id.general_kpl if getattr(log, 'vehicle_id', False) else 0.0
            dhaka_kpl = log.vehicle_id.dhaka_kpl if getattr(log, 'vehicle_id', False) else 0.0
            route_name = getattr(log, 'route_name', False) or getattr(log, 'route_id', False) and getattr(log.route_id, 'name', '') or ''
            kpl_type = getattr(log, 'kpl_type', '') or ''
            distance = getattr(log, 'distance', 0.0) or 0.0
            mov_qty = getattr(log, 'mov_qty', 0.0) or 0.0
            trip_qty = getattr(log, 'trip_qty', 0.0) or 0.0
            run_fuel = getattr(log, 'run_fuel', 0.0) or getattr(log, 'run_fuel_cons', 0.0) or 0.0
            ac_fuel = getattr(log, 'ac_fuel', 0.0) or 0.0
            tot_fuel = (run_fuel or 0.0) + (ac_fuel or 0.0)
            credit_taken = getattr(log, 'credit_fuel', 0.0) or 0.0
            cash_taken = getattr(log, 'cash_fuel', 0.0) or getattr(log, 'cash_taken', 0.0) or 0.0
            total_taken = (credit_taken or 0.0) + (cash_taken or 0.0)
            total_taken_tk = getattr(log, 'total_taken_tk', 0.0) or getattr(log, 'amount', 0.0) or 0.0
            balance = total_taken - tot_fuel

            sheet.write(row, 0, mvmt_id, text_fmt)
            sheet.write(row, 1, out_date.strftime('%d/%m/%Y') if out_date else (log.date.strftime('%d/%m/%Y') if getattr(log, 'date', False) else ''), center_fmt)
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
            row += 1

        # add signatures area at the bottom (3 rows after data)
        sig_row = row + 2
        sheet.merge_range(sig_row, 0, sig_row, 3, "Prepared By", text_fmt)
        sheet.merge_range(sig_row, 4, sig_row, 7, "Asst/ Dy.Manager, Dist./Transport", text_fmt)
        sheet.merge_range(sig_row, 8, sig_row, 11, "Manager, Transport", text_fmt)
        sheet.merge_range(sig_row, 12, sig_row, 15, "GM-Factory", text_fmt)
