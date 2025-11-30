from odoo import models, fields
from odoo.exceptions import UserError
import io
import base64
import xlsxwriter
from datetime import datetime

class AnnualQuantityReportWizard(models.TransientModel):
    _name = "annual.quantity.report.wizard"
    _description = "Annual Quantity Report Wizard"

    chilling_center_id = fields.Many2one(
        'res.company',
        string="Chilling Center",
        domain=[('is_chilling_center', '=', True)]
    )
    producer_ids = fields.Many2many('res.partner', string="Producers")
    year = fields.Selection(
        [(str(y), str(y)) for y in range(2000, datetime.today().year + 1)],
        string="Year", required=True, default=lambda self: str(datetime.today().year)
    )

    def action_generate_report(self):
        # Get head office company
        head_office = self.env['res.company'].sudo().search([
            ('is_head_office', '=', True)
        ], limit=1)

        if not head_office:
            raise UserError("No Head Office company found!")

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Annual Quantity Report')

        # Define formats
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

        header_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1,
            'text_wrap': True,
            'bg_color': '#4F81BD',
            'font_color': 'white'
        })

        cell_format = workbook.add_format({
            'align': 'center',
            'valign': 'vcenter',
            'border': 1
        })

        # Define headers (added Legacy ID column after Producer Code)
        headers = [
            "Chilling Center", "Collection Point", "Producer Name", "Producer Code",
            "Legacy ID", "Category", "Member Opening Date"
        ] + [f"{self.year}-{datetime(2000, m, 1).strftime('%B')}" for m in range(1, 13)]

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
                         "Annual Quantity Report", title_format)
        sheet.set_row(row_index, 25)
        row_index += 1

        # Write Date Range (Row 3)
        date_range_text = f"Date Range: 01-Jan-{self.year} to 31-Dec-{self.year}"
        sheet.merge_range(row_index, 0, row_index, total_columns - 1,
                         date_range_text, date_range_format)
        sheet.set_row(row_index, 20)
        row_index += 1

        # Write Headers (Row 4)
        header_row = row_index
        for col, text in enumerate(headers):
            sheet.write(header_row, col, text, header_format)
        sheet.set_row(header_row, 30)
        row_index += 1

        # Fetch data
        domain = [('state', '=', 'complete')]
        if self.chilling_center_id:
            domain.append(('chilling_center_id', '=', self.chilling_center_id.id))
        if self.year:
            domain.append(('date', '>=', f"{self.year}-01-01"))
            domain.append(('date', '<=', f"{self.year}-12-31"))

        collections = self.env['milk.collection'].search(domain)
        lines = collections.mapped('milk_collection_line_ids')
        if self.producer_ids:
            lines = lines.filtered(lambda l: l.partner_id in self.producer_ids)

        # Write data rows
        row = row_index
        partners = lines.mapped('partner_id')
        for partner in partners:
            partner_lines = lines.filtered(lambda l: l.partner_id == partner)

            monthly_qty = {m: 0 for m in range(1, 13)}
            for l in partner_lines:
                if l.collection_date:
                    m = l.collection_date.month
                    monthly_qty[m] += l.quantity

            if partner.is_farmer:
                category = "Farmer"
            elif partner.is_society_manager:
                category = "Society Manager"
            elif partner.is_model_farmer:
                category = "Model Farmer"
            else:
                category = ""

            values = [
                partner_lines[0].chilling_center_id.name if partner_lines else "",
                partner_lines[0].milk_collection_id.name if partner_lines else "",
                partner.name,
                partner.producer_code or "",
                partner.chilling_center_producer_code or "",
                category,
                partner.create_date.strftime('%d-%m-%Y') if partner.create_date else "",
            ] + [monthly_qty[m] for m in range(1, 13)]

            for col, val in enumerate(values):
                sheet.write(row, col, val, cell_format)
            row += 1

        # Set column widths
        sheet.set_column(0, len(headers) - 1, 18)

        workbook.close()
        output.seek(0)

        file_data = output.read()
        output.close()

        attachment = self.env['ir.attachment'].create({
            'name': f'annual_quantity_report_{self.year}.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(file_data),
            'res_model': 'annual.quantity.report.wizard',
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }