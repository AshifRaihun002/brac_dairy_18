from odoo import models, fields, _
from odoo.exceptions import UserError
import io, base64, xlsxwriter


class MilkCollectionAvgDailyReportWizard(models.TransientModel):
    _name = 'milk.collection.avg.daily.report.wizard'
    _description = "Milk Collection Average Daily Report Wizard"

    from_date = fields.Date(string="From Date", required=True)
    to_date = fields.Date(string="To Date", required=True)
    region_ids = fields.Many2many('region.region', string="Regions", required=True)
    area_ids = fields.Many2many('area.area', string="Areas")
    chilling_center_ids = fields.Many2many(
        'res.company',
        string="Chilling Centers",
        domain="[('is_chilling_center', '=', True)]"
    )

    def action_export_excel(self):
        if not self.from_date or not self.to_date:
            raise UserError(_("Please select From Date and To Date."))

        # Build domain
        domain = [
            ('date', '>=', self.from_date),
            ('date', '<=', self.to_date)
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

        # Group data: Region → Area → CC
        data = {}
        for rec in collections:
            region = rec.region_id.name or "Unknown Region"
            area = rec.area_id.name or "Unknown Area"
            cc = rec.chilling_center_id.name or "Unknown CC"

            data.setdefault(region, {})
            data[region].setdefault(area, {})
            data[region][area].setdefault(cc, 0)
            data[region][area][cc] += rec.total_milk_quantity

        # Days count for average
        days_count = (self.to_date - self.from_date).days + 1

        # Create Excel
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet("Milk Collection Avg Daily")

        # Define styles
        header_format = workbook.add_format({
            'bold': True,
            'bg_color': '#D3D3D3',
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

        # Write headers
        row = 0
        headers = ["Region", "Area", "Chilling Center", "Average Daily (Ltr)", "Total (Ltr)", "Remarks"]
        for col, h in enumerate(headers):
            sheet.write(row, col, h, header_format)

        # Fill rows with alternating colors
        for region, areas in data.items():
            for area, ccs in areas.items():
                for cc, total_qty in ccs.items():
                    row += 1
                    avg_qty = total_qty / days_count if days_count > 0 else 0

                    # Alternate row style
                    if row % 2 == 0:
                        txt_fmt, num_fmt = alt_row_format, alt_num_format
                    else:
                        txt_fmt, num_fmt = text_format, number_format

                    sheet.write(row, 0, region, txt_fmt)
                    sheet.write(row, 1, area, txt_fmt)
                    sheet.write(row, 2, cc, txt_fmt)
                    sheet.write(row, 3, round(avg_qty, 2), num_fmt)
                    sheet.write(row, 4, total_qty, num_fmt)
                    sheet.write(row, 5, "", txt_fmt)  # Remarks (user fills in Excel)

        workbook.close()
        output.seek(0)
        file_data = base64.b64encode(output.read())

        # Save as attachment
        attachment = self.env['ir.attachment'].create({
            'name': f'MilkCollectionAvgDaily_{self.from_date}_{self.to_date}.xlsx',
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
