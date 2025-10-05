from odoo import models, _

class FleetVehicleReportXlsx(models.AbstractModel):
    _name = "report.fleet_incident.fleet_vehicle_xlsx"
    _inherit = "report.report_xlsx.abstract"
    _description = "Fleet Vehicle XLSX Report"

    def generate_xlsx_report(self, workbook, data, wizard):
        sheet = workbook.add_worksheet("Vehicle Report")

        header_format = workbook.add_format({
            "bold": True, "bg_color": "#CCCCCC", "align": "center",
            "valign": "vcenter", "border": 1
        })
        text_format = workbook.add_format({"border": 1, "align": "left"})
        num_format = workbook.add_format({"border": 1, "align": "center"})
        title_fmt = workbook.add_format({'bold': True, 'align': 'center', "bg_color": "cyan",})


        headers = [
            "SL", "Veh. Code", "Veh. Reg. Number", "Operating Unit", "Op Sub-Unit",
            "Veh. Group", "Brand & Model", "Manuf. Yr", "Reg. Date", "Veh Rcv Date",
            "Age", "Engine CC", "Body Type", "AC Status", "Capacity (Kg/Ltr/Person)",
            "Fuel Type", "Genrl KPL", "Dhaka KPL", "Steering Sys.", "Racking Sys.",
            "Qty", "Remarks"
        ]

        title = f"Vehicle (RMT) Information"
        sheet.merge_range(0, 0, 0, len(headers), title, title_fmt)

        sheet.set_row(0, 26)
        sheet.set_row(1, 25)

        for col, header in enumerate(headers):
            sheet.write(1, col, header, header_format)

        vehicle_ids = self.env["fleet.vehicle"].browse(data.get("vehicle_ids"))
        row = 2
        for idx, v in enumerate(vehicle_ids, start=1):
            sheet.write(row, 0, idx, num_format)
            sheet.write(row, 1, v.vehicle_code or "", text_format)
            sheet.write(row, 2, v.license_plate or "", text_format)
            sheet.write(row, 3, v.operating_unit_id.name or "", text_format)
            sheet.write(row, 4, v.op_sub_unit_id.name or "", text_format)
            sheet.write(row, 5, v.vehicle_group_id.name or "", text_format)
            sheet.write(row, 6, v.model_id.brand_id.name + " " + v.model_id.name if v.model_id else "", text_format)
            sheet.write(row, 7, v.manuf_year or "", num_format)
            sheet.write(row, 8, str(v.reg_date or ""), text_format)
            sheet.write(row, 9, str(v.vehicle_rcv_date or ""), text_format)
            sheet.write(row, 10, v.age or 0, num_format)
            sheet.write(row, 11, v.engine_cc or 0, num_format)
            sheet.write(row, 12, dict(v._fields["fleet_body_type"].selection).get(v.fleet_body_type, ""), text_format)
            sheet.write(row, 13, dict(v._fields["ac_status"].selection).get(v.ac_status, ""), text_format)
            sheet.write(row, 14, v.capacity or 0, num_format)
            sheet.write(row, 15, dict(v._fields["fuel_type"].selection).get(v.fuel_type, ""), text_format)
            sheet.write(row, 16, v.general_kpl or 0, num_format)
            sheet.write(row, 17, v.dhaka_kpl or 0, num_format)
            sheet.write(row, 18, dict(v._fields["steering_sys"].selection).get(v.steering_sys, ""), text_format)
            sheet.write(row, 19, v.racking_sys or "", text_format)
            sheet.write(row, 20, 1, num_format)
            sheet.write(row, 21, v.remarks or "", text_format)
            row += 1
