from odoo import models

class FleetTripReportXlsx(models.AbstractModel):
    _name = 'report.fleet_management.fleet_driver_detailed_report_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Fleet Drive Detailed Report XLSX'

    def generate_xlsx_report(self, workbook, data, trips):
        # if not trips:
        trips = self.env['hr.employee'].browse(data.get('trip_ids', []))

        header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1, 'bg_color': '#D9D9D9'
        })
        text_format = workbook.add_format({'border': 1, 'align': 'left'})
        center_format = workbook.add_format({'border': 1, 'align': 'center', 'valign': 'vcenter', 'bold': True, "bg_color": "cyan"})
        number_format = workbook.add_format({'border': 1, 'align': 'right', 'num_format': '#,##0.00'})
        date_format = workbook.add_format({'border': 1, 'align': 'center', 'num_format': 'dd-mm-yyyy'})

        sheet = workbook.add_worksheet("Fleet Driver Detailed Report")
        sheet.freeze_panes(2, 0)

        # Headers for all 42 columns
        headers = [
            "S.L", "PIN", "Joining Date", "Service Length", "Name Of Driver", "Driver Status", "Father's Name", "Issue Date",
            "Expiry Date", "Blood Group", "Working Field", "Training History", "Driver Designation", "Village Name", "Post Office", "Upzilla/PS", "District",
            "DoB", "Salary", "Contact Information", "Alternative Contact No", "Bank Name", "Branch Name", "Bank Account No",
            "Identification Type", "Identification No", "License Category"
        ]
        sheet.merge_range(0, 0, 0, len(headers), 'Driver Detailed Report', center_format)


        sheet.write_row(1, 0, headers, header_format)

        row = 2
        sl_no = 1
        for trip in trips:
            vals = [
                int(sl_no),
                trip.pin or '',
                trip.join_date or '',
                trip.service_length or '',
                trip.name or '',
                dict(trip._fields['driver_status'].selection).get(trip.driver_status, '') or '',
                trip.party_father_name or '',
                trip.issue_date or '',
                trip.expiry_date or '',
                trip.blood_group or '',
                trip.working_field or '',
                trip.training_history or '',
                dict(trip._fields['driver_designation'].selection).get(trip.driver_designation, '') or '',
                trip.address_village or '',
                trip.address_post_office or '',
                trip.address_upzilla or '',
                trip.address_district or '',
                trip.birthday or '',
                trip.basic_salary or '',
                trip.contact_information or '',
                trip.alternate_contact_no or '',
                trip.bank_name.name if trip.bank_name else '',
                trip.branch_name or '',
                trip.bank_account_no or '',
                dict(trip._fields['identification_type'].selection).get(trip.identification_type, '') or '',
                trip.identification_no or '',
                trip.license_category or '',
            ]

            #
            for col, val in enumerate(vals):
                if col == 0:
                    sheet.write(row, col, int(val), workbook.add_format({
                        'align': 'right',
                        'border': 1,
                    }))

                elif isinstance(val, (float, int)):
                    sheet.write(row, col, val, number_format)
                elif hasattr(val, 'strftime'):
                    sheet.write(row, col, val, date_format)
                else:
                    sheet.write(row, col, val, text_format)
                sheet.set_column(col, col, 16)

            row += 1
            sl_no += 1
