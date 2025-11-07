from odoo import models, fields, _
from odoo.exceptions import UserError
import io
import base64
import xlsxwriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch


class FatBasedFiltrationReportWizard(models.TransientModel):
    _name = "milk.collection.fat_based.report.wizard"
    _description = "Fat Based Filtration Report Wizard"

    from_date = fields.Date(string="From Date", required=True)
    to_date = fields.Date(string="To Date", required=True)
    fat_from = fields.Float(string="From Fat", required=True)
    fat_to = fields.Float(string="To Fat", required=True)
    cc_ids = fields.Many2many('res.company', string="Chilling Centers",
                              domain=[('is_chilling_center', '=', True)])

    def _get_filtered_lines(self):
        """Common method to get filtered lines"""
        if self.from_date > self.to_date:
            raise UserError(_("From Date cannot be greater than To Date"))
        if self.fat_from > self.fat_to:
            raise UserError(_("From Fat cannot be greater than To Fat"))

        domain = [
            ('collection_date', '>=', self.from_date),
            ('collection_date', '<=', self.to_date),
            ('state', '=', 'complete'),
            ('fat', '>=', self.fat_from),
            ('fat', '<=', self.fat_to),
        ]
        if self.cc_ids:
            domain.append(('chilling_center_id', 'in', self.cc_ids.ids))

        lines = self.env['milk.collection.line'].search(domain, order="chilling_center_id, collection_date asc")

        if not lines:
            raise UserError(_("No records found for given criteria."))

        return lines

    def action_generate_report(self):
        # Get head office company
        head_office = self.env['res.company'].sudo().search([
            ('is_head_office', '=', True)
        ], limit=1)

        if not head_office:
            raise UserError("No Head Office company found!")

        lines = self._get_filtered_lines()

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Fat Based Report')

        # Format definitions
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
            'font_size': 11,
            'align': 'center',
            'valign': 'vcenter',
            'fg_color': '#E7E6E6',
            'border': 1
        })

        header_fmt = workbook.add_format({
            'bold': True,
            'align': 'center',
            'border': 1,
            'bg_color': '#4F81BD',
            'font_color': 'white'
        })

        cell_fmt = workbook.add_format({'align': 'center', 'border': 1})
        num_fmt = workbook.add_format({'num_format': '#,##0.00', 'align': 'center', 'border': 1})
        total_fmt = workbook.add_format({'bold': True, 'align': 'center', 'border': 1, 'bg_color': '#FCE4D6'})

        headers = [
            "S.No.", "CC Code", "CC Name", "Producer Code", "Legacy ID", "Producer Name",
            "Category", "Procurement Date", "Supply (Shift)",
            "Fat %", "SNF %", "CLR %", "Quantity"
        ]

        # Calculate total columns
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
                         'Fat SNF, CLR Filtration Report', title_format)
        sheet.set_row(row_index, 25)
        row_index += 1

        # Write Date Range (Row 3)
        date_range_text = f"Date Range: {self.from_date.strftime('%d-%m-%Y')} to {self.to_date.strftime('%d-%m-%Y')}"
        sheet.merge_range(row_index, 0, row_index, total_columns - 1,
                         date_range_text, date_range_format)
        sheet.set_row(row_index, 20)
        row_index += 1

        # Write Fat Range (Row 4) - NEW
        fat_range_text = f"Fat Range: {self.fat_from:.2f}% to {self.fat_to:.2f}%"
        sheet.merge_range(row_index, 0, row_index, total_columns - 1,
                         fat_range_text, date_range_format)
        sheet.set_row(row_index, 20)
        row_index += 1

        # Write headers (Row 5)
        header_row = row_index
        for col, header in enumerate(headers):
            sheet.write(header_row, col, header, header_fmt)
        sheet.set_row(header_row, 30)
        row_index += 1

        # Write data rows
        row = row_index
        sl_no = 1
        current_cc = None
        cc_total_qty = 0.0

        for line in lines:
            partner = line.partner_id
            cc = line.chilling_center_id

            if current_cc and cc != current_cc:
                sheet.write(row, 0, "", total_fmt)
                sheet.write(row, 1, current_cc.cc_code or '', total_fmt)
                sheet.write(row, 2, current_cc.name or '', total_fmt)
                sheet.write(row, 3, "", total_fmt)
                sheet.write(row, 4, "", total_fmt)
                sheet.write(row, 5, "TOTAL", total_fmt)
                sheet.write(row, 6, "", total_fmt)
                sheet.write(row, 7, "", total_fmt)
                sheet.write(row, 8, "", total_fmt)
                sheet.write(row, 9, "", total_fmt)
                sheet.write(row, 10, "", total_fmt)
                sheet.write(row, 11, "", total_fmt)
                sheet.write(row, 12, cc_total_qty, num_fmt)
                row += 1
                cc_total_qty = 0.0

            current_cc = cc
            cc_total_qty += line.quantity

            if partner.is_farmer:
                category = "Farmer"
            elif partner.is_society_manager:
                category = "Society Manager"
            elif partner.is_model_farmer:
                category = "Model Farmer"
            else:
                category = ""

            values = [
                sl_no,
                cc.cc_code or '',
                cc.name or '',
                partner.producer_code or '',
                partner.chilling_center_producer_code or '',
                partner.name or '',
                category,
                line.collection_date.strftime("%d-%m-%Y") if line.collection_date else '',
                line.milk_collection_id.shift or '',
                line.fat,
                line.snf,
                line.clr,
                line.quantity,
            ]

            for col, val in enumerate(values):
                fmt = num_fmt if isinstance(val, (int, float)) and col >= 9 else cell_fmt
                sheet.write(row, col, val, fmt)

            row += 1
            sl_no += 1

        if current_cc:
            sheet.write(row, 0, "", total_fmt)
            sheet.write(row, 1, current_cc.cc_code or '', total_fmt)
            sheet.write(row, 2, current_cc.name or '', total_fmt)
            sheet.write(row, 3, "", total_fmt)
            sheet.write(row, 4, "", total_fmt)
            sheet.write(row, 5, "TOTAL", total_fmt)
            sheet.write(row, 6, "", total_fmt)
            sheet.write(row, 7, "", total_fmt)
            sheet.write(row, 8, "", total_fmt)
            sheet.write(row, 9, "", total_fmt)
            sheet.write(row, 10, "", total_fmt)
            sheet.write(row, 11, "", total_fmt)
            sheet.write(row, 12, cc_total_qty, num_fmt)

        sheet.set_column(0, len(headers) - 1, 18)
        workbook.close()
        output.seek(0)

        attachment = self.env['ir.attachment'].create({
            'name': f'fat_based_filtration_{self.from_date}_{self.to_date}.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(output.read()),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }

    def action_generate_pdf_report(self):
        # Get head office company
        head_office = self.env['res.company'].sudo().search([
            ('is_head_office', '=', True)
        ], limit=1)

        if not head_office:
            raise UserError("No Head Office company found!")

        lines = self._get_filtered_lines()

        output = io.BytesIO()
        doc = SimpleDocTemplate(output, pagesize=landscape(A4), rightMargin=30, leftMargin=30,
                                topMargin=30, bottomMargin=18)

        elements = []
        styles = getSampleStyleSheet()

        # Center aligned styles for all headings
        centered_style_company = styles['Heading1']
        centered_style_company.alignment = 1
        centered_style_company.fontSize = 18
        centered_style_company.spaceAfter = 6

        centered_style_address = styles['Normal']
        centered_style_address.alignment = 1
        centered_style_address.fontSize = 10
        centered_style_address.spaceAfter = 12

        centered_style_heading = styles['Heading2']
        centered_style_heading.alignment = 1
        centered_style_heading.fontSize = 14
        centered_style_heading.spaceAfter = 8

        centered_style_subheading = styles['Normal']
        centered_style_subheading.alignment = 1
        centered_style_subheading.fontSize = 11
        centered_style_subheading.spaceAfter = 12

        # Add company name
        company_name = Paragraph(f"<b>{head_office.name or ''}</b>", centered_style_company)
        elements.append(company_name)

        # Add company address
        company_address = Paragraph(head_office.street or '', centered_style_address)
        elements.append(company_address)

        # Add main heading
        main_heading = Paragraph("<b>Fat SNF, CLR Filtration Report</b>", centered_style_heading)
        elements.append(main_heading)

        # Add date range
        date_range = f"Date Range: {self.from_date.strftime('%d-%m-%Y')} to {self.to_date.strftime('%d-%m-%Y')}"
        date_paragraph = Paragraph(date_range, centered_style_subheading)
        elements.append(date_paragraph)

        # Add fat range - NEW
        fat_range = f"Fat Range: {self.fat_from:.2f}% to {self.fat_to:.2f}%"
        fat_range_paragraph = Paragraph(fat_range, centered_style_subheading)
        elements.append(fat_range_paragraph)

        # Add some space before table
        elements.append(Spacer(1, 8))

        # Prepare data for table
        data = []
        headers = [
            "S.No.", "CC Code", "CC Name", "Producer Code", "Legacy ID", "Producer Name",
            "Category", "Procurement Date", "Supply (Shift)",
            "Fat", "Snf", "Clr", "Quantity"
        ]
        data.append(headers)

        sl_no = 1
        current_cc = None
        cc_total_qty = 0.0

        for line in lines:
            partner = line.partner_id
            cc = line.chilling_center_id

            if current_cc and cc != current_cc:
                total_row = [
                    "",
                    current_cc.cc_code or '',
                    current_cc.name or '',
                    "",
                    "",
                    "TOTAL",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    f"{cc_total_qty:.2f}"
                ]
                data.append(total_row)
                cc_total_qty = 0.0

            current_cc = cc
            cc_total_qty += line.quantity

            if partner.is_farmer:
                category = "Farmer"
            elif partner.is_society_manager:
                category = "Society Manager"
            elif partner.is_model_farmer:
                category = "Model Farmer"
            else:
                category = ""

            row_data = [
                str(sl_no),
                cc.cc_code or '',
                cc.name or '',
                partner.producer_code or '',
                partner.chilling_center_producer_code or '',
                partner.name or '',
                category,
                line.collection_date.strftime("%d-%m-%Y") if line.collection_date else '',
                line.milk_collection_id.shift or '',
                f"{line.fat:.2f}",
                f"{line.snf:.2f}",
                f"{line.clr:.2f}",
                f"{line.quantity:.2f}",
            ]
            data.append(row_data)
            sl_no += 1

        if current_cc:
            total_row = [
                "",
                current_cc.cc_code or '',
                current_cc.name or '',
                "",
                "",
                "TOTAL",
                "",
                "",
                "",
                "",
                "",
                "",
                f"{cc_total_qty:.2f}"
            ]
            data.append(total_row)

        # Create table
        table = Table(data, repeatRows=1)

        # Apply table style
        table_style = TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4F81BD')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 8),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 1), (-1, -1), 7),
        ])

        # Highlight total rows
        for i, row in enumerate(data):
            if i > 0 and len(row) > 5 and row[5] == "TOTAL":
                table_style.add('BACKGROUND', (0, i), (-1, i), colors.HexColor('#FCE4D6'))
                table_style.add('FONTNAME', (0, i), (-1, i), 'Helvetica-Bold')

        table.setStyle(table_style)
        elements.append(table)

        doc.build(elements)
        output.seek(0)

        attachment = self.env['ir.attachment'].create({
            'name': f'fat_based_filtration_{self.from_date}_{self.to_date}.pdf',
            'type': 'binary',
            'datas': base64.b64encode(output.read()),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/pdf'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }