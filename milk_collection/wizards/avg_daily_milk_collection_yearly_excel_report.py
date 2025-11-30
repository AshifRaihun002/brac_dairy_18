from odoo import models, fields, _
from odoo.exceptions import UserError
import io, base64, xlsxwriter
from datetime import date


class MilkCollectionAvgDailyReportWizard(models.TransientModel):
    _name = 'milk.collection.avg.daily.report.wizard'
    _description = "Milk Collection Average Daily Report Wizard"

    year = fields.Selection(
        selection='_get_year_selection',
        string="Year",
        required=True,
        default=lambda self: str(date.today().year)
    )
    region_ids = fields.Many2many('region.region', string="Regions", required=True)
    area_ids = fields.Many2many('area.area', string="Areas")
    chilling_center_ids = fields.Many2many(
        'res.company',
        string="Chilling Centers",
        domain="[('is_chilling_center', '=', True)]"
    )

    def _get_year_selection(self):
        """Generate year selection from 2000 to current year"""
        current_year = date.today().year
        return [(str(year), str(year)) for year in range(2000, current_year + 1)]

    def action_export_excel(self):
        if not self.year:
            raise UserError(_("Please select a Year."))

        # Calculate date range for the selected year
        from_date = date(int(self.year), 1, 1)
        to_date = date(int(self.year), 12, 31)

        # Get head office company
        head_office = self.env['res.company'].sudo().search([
            ('is_head_office', '=', True)
        ], limit=1)

        if not head_office:
            raise UserError("No Head Office company found!")

        domain = [
            ('date', '>=', from_date),
            ('date', '<=', to_date),
            ('state', '=', 'complete')
        ]
        if self.region_ids:
            domain.append(('region_id', 'in', self.region_ids.ids))
        if self.area_ids:
            domain.append(('area_id', 'in', self.area_ids.ids))
        if self.chilling_center_ids:
            domain.append(('chilling_center_id', 'in', self.chilling_center_ids.ids))

        collections = self.env['milk.collection'].search(domain)

        if not collections:
            raise UserError(_("No milk collection data found for the selected criteria."))

        data = {}
        for rec in collections:
            region = rec.region_id.name or "Unknown Region"
            area = rec.area_id.name or "Unknown Area"
            cc = rec.chilling_center_id.name or "Unknown CC"

            data.setdefault(region, {})
            data[region].setdefault(area, {})
            data[region][area].setdefault(cc, 0)
            data[region][area][cc] += rec.total_milk_quantity

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet("Milk Collection Avg Daily")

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

        year_format = workbook.add_format({
            'bold': True,
            'font_size': 11,
            'align': 'center',
            'valign': 'vcenter',
            'fg_color': '#E7E6E6',
            'border': 1
        })

        header_format = workbook.add_format({
            'bold': True,
            'bg_color': '#4F81BD',
            'font_color': 'white',
            'border': 1,
            'align': 'center',
            'valign': 'vcenter'
        })

        text_format = workbook.add_format({'border': 1, 'align': 'left', 'valign': 'vcenter'})
        number_format = workbook.add_format({'border': 1, 'align': 'right', 'valign': 'vcenter'})
        alt_row_format = workbook.add_format({'border': 1, 'align': 'left', 'valign': 'vcenter', 'bg_color': '#F9F9F9'})
        alt_num_format = workbook.add_format({'border': 1, 'align': 'right', 'valign': 'vcenter', 'bg_color': '#F9F9F9'})

        # Set column widths
        sheet.set_column('A:A', 20)
        sheet.set_column('B:B', 20)
        sheet.set_column('C:C', 25)
        sheet.set_column('D:D', 20)
        sheet.set_column('E:E', 20)
        sheet.set_column('F:F', 30)

        # Define headers
        headers = ["Region", "Area", "Chilling Center", "Average Daily (Ltr)", "Total (Ltr)", "Remarks"]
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
                         'Milk Collection Average Daily Report', title_format)
        sheet.set_row(row_index, 25)
        row_index += 1

        # Write Year (Row 3)
        year_text = f"Year: {self.year}"
        sheet.merge_range(row_index, 0, row_index, total_columns - 1,
                         year_text, year_format)
        sheet.set_row(row_index, 20)
        row_index += 1

        # Write Headers (Row 4)
        header_row = row_index
        for col, h in enumerate(headers):
            sheet.write(header_row, col, h, header_format)
        sheet.set_row(header_row, 30)
        row_index += 1

        # Write data rows
        row = row_index
        for region, areas in data.items():
            for area, ccs in areas.items():
                for cc, total_qty in ccs.items():
                    # Divide by 360 for average daily calculation
                    avg_qty = total_qty / 360

                    # Alternate row style (adjusted for header offset)
                    if (row - row_index) % 2 == 0:
                        txt_fmt, num_fmt = text_format, number_format
                    else:
                        txt_fmt, num_fmt = alt_row_format, alt_num_format

                    sheet.write(row, 0, region, txt_fmt)
                    sheet.write(row, 1, area, txt_fmt)
                    sheet.write(row, 2, cc, txt_fmt)
                    sheet.write(row, 3, round(avg_qty, 2), num_fmt)
                    sheet.write(row, 4, total_qty, num_fmt)
                    sheet.write(row, 5, "", txt_fmt)
                    row += 1

        workbook.close()
        output.seek(0)
        file_data = base64.b64encode(output.read())

        attachment = self.env['ir.attachment'].create({
            'name': f'MilkCollectionAvgDaily_{self.year}.xlsx',
            'type': 'binary',
            'datas': file_data,
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }