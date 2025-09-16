from odoo import models

class FleetTripReportXlsx(models.AbstractModel):
    _name = 'report.fleet_management.fleet_driver_detailed_report_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Fleet Drive Detailed Report XLSX'

    def generate_xlsx_report(self, workbook, data, trips):
        header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1, 'bg_color': '#D9D9D9'
        })
        text_format = workbook.add_format({'border': 1, 'align': 'left'})
        center_format = workbook.add_format({'border': 1, 'align': 'center'})
        number_format = workbook.add_format({'border': 1, 'align': 'right', 'num_format': '#,##0.00'})
        date_format = workbook.add_format({'border': 1, 'align': 'center', 'num_format': 'dd-mm-yyyy'})

        sheet = workbook.add_worksheet("Fleet Trip Report")
        sheet.freeze_panes(2, 0)

        # Headers for all 42 columns
        headers = [
            "Vehicle", "Driver", "Helper", "Start Date", "End Date",
            "Start KM", "End KM", "Standard KM", "Fuel Issued", "Fuel Used",
            "Fuel Standard", "Trip Expense", "Allowance", "Toll/Other", "Remarks",
            "Class", "Board", "Year of Passing", "Result", "Company",
            "Department", "Place of Joining", "Salary", "SA", "Report To",
            "Training Start", "Training End", "Contact No", "Alternate Contact", "Home Phone No",
            "License No", "1st Issue Date", "Expire Date", "Blood Group", "Working Field",
            "Training History", "Interview Status", "Comments", "Remarks (HR)"
        ]

        sheet.write_row(1, 0, headers, header_format)

        # row = 2
        # for trip in trips:
        #     vals = [
        #         trip.vehicle_id.name or '',
        #         trip.driver_id.name or '',
        #         trip.helper_id.name or '',
        #         trip.start_date or '',
        #         trip.end_date or '',
        #         trip.start_km or 0,
        #         trip.end_km or 0,
        #         trip.standard_km or 0,
        #         trip.fuel_issued or 0,
        #         trip.fuel_used or 0,
        #         trip.fuel_standard or 0,
        #         trip.trip_expense or 0,
        #         trip.allowance or 0,
        #         trip.toll_other or 0,
        #         trip.remarks or '',
        #         trip.class_name or '',
        #         trip.board or '',
        #         trip.year_of_passing or '',
        #         trip.result or '',
        #         trip.company or '',
        #         trip.department or '',
        #         trip.place_of_joining or '',
        #         trip.salary or 0,
        #         trip.sa or '',
        #         trip.report_to or '',
        #         trip.training_start or '',
        #         trip.training_end or '',
        #         trip.contact_no or '',
        #         trip.alternate_contact_no or '',
        #         trip.home_phone_no or '',
        #         trip.license_no or '',
        #         trip.issue_date or '',
        #         trip.expire_date or '',
        #         trip.blood_group or '',
        #         trip.working_field or '',
        #         trip.training_history or '',
        #         trip.interview_status or '',
        #         trip.comments or '',
        #         trip.hr_remarks or '',
        #     ]
        #
        #     for col, val in enumerate(vals):
        #         if isinstance(val, float):
        #             sheet.write(row, col, val, number_format)
        #         elif isinstance(val, str):
        #             sheet.write(row, col, val, text_format)
        #         else:
        #             sheet.write(row, col, val, date_format if col in [3, 4, 25, 26, 31, 32] else text_format)
        #
        #     row += 1
