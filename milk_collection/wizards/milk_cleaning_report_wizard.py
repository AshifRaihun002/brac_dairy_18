import io
import base64
import xlsxwriter
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class MilkCleaningReportWizard(models.TransientModel):
    _name = 'milk.cleaning.report.wizard'
    _description = 'Milk Cleaning Report Wizard'

    from_date = fields.Date(string="From Date", required=True, default=fields.Date.context_today)
    to_date = fields.Date(string="To Date", required=True, default=fields.Date.context_today)
    region_id = fields.Many2one('region.region', string="Region")
    area_id = fields.Many2one('area.area', string="Area", domain="[('region_id', '=', region_id)]")
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center",
                                         domain="[('is_chilling_center', '=', True), ('area_id', '=', area_id)]")

    @api.onchange('region_id')
    def _onchange_region_id(self):
        self.area_id = False
        self.chilling_center_id = False

    @api.onchange('area_id')
    def _onchange_area_id(self):
        self.chilling_center_id = False

    @api.constrains('from_date', 'to_date')
    def _check_dates(self):
        for rec in self:
            if rec.from_date and rec.to_date and rec.from_date > rec.to_date:
                raise UserError(_("From Date must be earlier than or equal to To Date."))

    def action_generate_report(self):
        # Build domain for filtering records
        domain = [
            ('date', '>=', self.from_date),
            ('date', '<=', self.to_date),
            ('state', '=', 'complete')
        ]

        if self.region_id:
            domain.append(('region_id', '=', self.region_id.id))

        if self.area_id:
            domain.append(('area_id', '=', self.area_id.id))

        if self.chilling_center_id:
            domain.append(('chilling_center_id', '=', self.chilling_center_id.id))

        # Search for records
        records = self.env['milk.cleaning'].sudo().search(domain, order='date asc')

        if not records:
            raise UserError(_("No records found for the selected criteria."))

        # Generate Excel Report
        return self._generate_excel_report(records)

    def _generate_excel_report(self, records):
        # Get head office company
        head_office = self.env['res.company'].sudo().search([
            ('is_head_office', '=', True)
        ], limit=1)

        if not head_office:
            raise UserError("No Head Office company found!")

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Milk Cleaning Report')

        # Formats
        company_name_format = workbook.add_format({
            'bold': True,
            'font_size': 18,
            'align': 'center',
            'valign': 'vcenter',
            'fg_color': '#D9E1F2',
            'border': 1
        })

        company_address_format = workbook.add_format({
            'font_size': 10,
            'align': 'center',
            'valign': 'vcenter',
            'fg_color': '#E7E6E6',
            'border': 1
        })

        title_format = workbook.add_format({
            'bold': True,
            'font_size': 16,
            'align': 'center',
            'valign': 'vcenter',
            'fg_color': '#D9E1F2',
            'border': 1
        })

        date_range_format = workbook.add_format({
            'bold': True,
            'font_size': 12,
            'align': 'center',
            'valign': 'vcenter',
            'fg_color': '#F2F2F2',
            'border': 1
        })

        group_header_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1,
            'fg_color': '#E7E6E6',
            'font_size': 11
        })

        sub_header_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1,
            'text_wrap': True,
            'bg_color': '#4F81BD',
            'font_color': 'white'
        })

        cell_format = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'border': 1})
        bool_yes = workbook.add_format({'align': 'center', 'border': 1, 'bg_color': '#C6EFCE'})
        bool_no = workbook.add_format({'align': 'center', 'border': 1, 'bg_color': '#FFC7CE'})

        # Headers
        headers = [
            "Date", "Chilling Center", "CIP Start Time", "75°C Hot Water (10 min)", "3% SU-120 (10 min)",
            "70-80°C Hot Water (10-20 min)", "Normal Water (10-20 min)", "CIP End Time", "Total Time (Hrs)",
            "Worker Health", "Dress", "Nail", "Hair", "Apron", "Hair Cap", "Mask", "Gumboot",
            "Lacto Meter", "Cylinder", "Pipette", "Test Tube", "Test Tube Rack",
            "Butyro Meter", "Butyro Meter Rack", "Lab Table",
            "Milk Can", "Strainer Cloth", "Milk Receiving Tank", "Delivery Pipe", "Delivery Pipe Mouth",
            "Generator", "Centrifuge Machine", "Other Equipment",
            "Lab Assistant", "In-Charge", "Remarks"
        ]
        total_columns = len(headers)

        row_index = 0

        # Write Company Name (Row 0)
        sheet.merge_range(row_index, 0, row_index, total_columns - 1,
                          head_office.name or '', company_name_format)
        sheet.set_row(row_index, 30)
        row_index += 1

        # Write Company Address (Row 1)
        company_address = head_office.street or ''
        if head_office.city:
            company_address += ', ' + head_office.city
        if head_office.state_id:
            company_address += ', ' + head_office.state_id.name
        if head_office.zip:
            company_address += ' - ' + head_office.zip
        sheet.merge_range(row_index, 0, row_index, total_columns - 1,
                          company_address, company_address_format)
        sheet.set_row(row_index, 20)
        row_index += 1

        # Write Title (Row 2)
        sheet.merge_range(row_index, 0, row_index, total_columns - 1,
                          "Milk Cleaning Register", title_format)
        sheet.set_row(row_index, 25)
        row_index += 1

        # Write Date Range (Row 3)
        date_range_text = f"Period: {self.from_date.strftime('%d-%b-%Y')} to {self.to_date.strftime('%d-%b-%Y')}"
        sheet.merge_range(row_index, 0, row_index, total_columns - 1,
                          date_range_text, date_range_format)
        sheet.set_row(row_index, 20)
        row_index += 1

        # Filter Information (Row 4)
        filter_parts = []
        if self.region_id:
            filter_parts.append(f"Region: {self.region_id.name}")
        if self.area_id:
            filter_parts.append(f"Area: {self.area_id.name}")
        if self.chilling_center_id:
            filter_parts.append(f"Chilling Center: {self.chilling_center_id.name}")

        if filter_parts:
            filter_text = " | ".join(filter_parts)
            sheet.merge_range(row_index, 0, row_index, total_columns - 1,
                              filter_text, group_header_format)
            sheet.set_row(row_index, 20)
            row_index += 1

        # Empty row for spacing
        row_index += 1

        # Group Headers
        group_headers_row = row_index
        sheet.merge_range(group_headers_row, 0, group_headers_row, 1,
                          "General Info", group_header_format)
        sheet.merge_range(group_headers_row, 2, group_headers_row, 8,
                          "Milk Cooling Tank CIP", group_header_format)
        sheet.merge_range(group_headers_row, 9, group_headers_row, 16,
                          "Personal Hygiene", group_header_format)
        sheet.merge_range(group_headers_row, 17, group_headers_row, 24,
                          "Lab Equipment Hygiene", group_header_format)
        sheet.merge_range(group_headers_row, 25, group_headers_row, 29,
                          "Milk Handling related Instruments", group_header_format)
        sheet.merge_range(group_headers_row, 30, group_headers_row, 32,
                          "Other Equipment", group_header_format)
        sheet.merge_range(group_headers_row, 33, group_headers_row, 35,
                          "Evaluator", group_header_format)
        sheet.set_row(group_headers_row, 25)
        row_index += 1

        # Sub-Headers
        sub_header_row = row_index
        for col, text in enumerate(headers):
            sheet.write(sub_header_row, col, text, sub_header_format)
        sheet.set_row(sub_header_row, 30)
        row_index += 1

        # Data Rows
        row = row_index
        for rec in records:
            values = [
                rec.date.strftime("%Y-%m-%d") if rec.date else "",
                rec.chilling_center_id.name or "",
                rec.cip_start_time.strftime("%Y-%m-%d %H:%M") if rec.cip_start_time else "",
                "Yes" if rec.seventy_five_hot_water else "No",
                "Yes" if rec.three_su_one_twenty else "No",
                "Yes" if rec.seventy_eighty_hot_water else "No",
                "Yes" if rec.normal_water else "No",
                rec.cip_end_time.strftime("%Y-%m-%d %H:%M") if rec.cip_end_time else "",
                rec.total_time or "",
                "Yes" if rec.worker_health else "No",
                "Yes" if rec.dress else "No",
                "Yes" if rec.nail else "No",
                "Yes" if rec.hair else "No",
                "Yes" if rec.appron else "No",
                "Yes" if rec.hair_cap else "No",
                "Yes" if rec.mask else "No",
                "Yes" if rec.gamboot else "No",
                "Yes" if rec.lacto_meter else "No",
                "Yes" if rec.cylinder else "No",
                "Yes" if rec.pipette else "No",
                "Yes" if rec.test_tube else "No",
                "Yes" if rec.test_tube_rack else "No",
                "Yes" if rec.beutaro_meter else "No",
                "Yes" if rec.beutaro_meter_rack else "No",
                "Yes" if rec.lab_table else "No",
                "Yes" if rec.milk_can else "No",
                "Yes" if rec.chakni_kapor else "No",
                "Yes" if rec.milk_receive_tank else "No",
                "Yes" if rec.delivery_pipe else "No",
                "Yes" if rec.delivery_pipe_mukh else "No",
                "Yes" if rec.generator else "No",
                "Yes" if rec.cetrifuse_machine else "No",
                "Yes" if rec.other_equipment else "No",
                rec.lab_assiatant or "",
                rec.in_charge or "",
                rec.remark or "",
            ]
            for col, val in enumerate(values):
                fmt = bool_yes if val == "Yes" else bool_no if val == "No" else cell_format
                sheet.write(row, col, val, fmt)
            row += 1

        # Set column widths
        sheet.set_column(0, 0, 12)  # Date
        sheet.set_column(1, 1, 25)  # Chilling Center
        sheet.set_column(2, len(headers) - 1, 20)

        workbook.close()

        output.seek(0)
        file_data = output.read()
        output.close()

        # Create attachment
        filename = f'milk_cleaning_report_{self.from_date}_{self.to_date}.xlsx'
        attachment = self.env['ir.attachment'].create({
            'name': filename,
            'type': 'binary',
            'datas': base64.b64encode(file_data),
            'res_model': 'milk.cleaning.report.wizard',
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }