from odoo import models, fields
from odoo.exceptions import UserError
import io
import xlsxwriter
import base64

class MilkGivenProducerCountExcelReportWizard(models.TransientModel):
    _name = 'milk.given.producer.count.excel.report.wizard'
    _description = 'Milk Given Producer Count Excel Report Wizard'

    from_date = fields.Date(string="From Date", required=True)
    to_date = fields.Date(string="To Date", required=True)
    region_ids = fields.Many2many('region.region', string="Regions", required=True)
    area_ids = fields.Many2many('area.area', string="Areas")
    chilling_center_ids = fields.Many2many('res.company', string="Chilling Centers")

    def action_export_excel(self):
        if not self.from_date or not self.to_date or not self.region_ids:
            raise UserError("From Date, To Date, and Regions are required.")

        # ==== Get filtered chilling centers ====
        domain = [('is_chilling_center', '=', True), ('region_id', 'in', self.region_ids.ids)]
        if self.area_ids:
            domain.append(('area_id', 'in', self.area_ids.ids))
        if self.chilling_center_ids:
            domain.append(('id', 'in', self.chilling_center_ids.ids))

        ccs = self.env['res.company'].search(domain)

        data = {}
        for cc in ccs:
            region = cc.region_id.name
            area = cc.area_id.name
            cc_name = cc.name

            if region not in data:
                data[region] = {}
            if area not in data[region]:
                data[region][area] = {}
            if cc_name not in data[region][area]:
                data[region][area][cc_name] = {m: set() for m in range(1, 13)}

            records = self.env['milk.collection'].search([
                ('date', '>=', self.from_date),
                ('date', '<=', self.to_date),
                ('chilling_center_id', '=', cc.id),
                ('state', '=', 'complete'),
            ])
            for rec in records:
                for line in rec.milk_collection_line_ids:
                 if line.partner_id:
                    month = rec.date.month
                    data[region][area][cc_name][month].add(line.partner_id.id)

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet("Milk Producer Count")
        title_format = workbook.add_format({
            'bold': True, 'font_size': 14, 'align': 'center', 'valign': 'vcenter'
        })
        header_format = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter', 'border': 1})
        area_format = workbook.add_format({'bold': True, 'bg_color': '#D9E1F2', 'border': 1})
        region_format = workbook.add_format({'bold': True, 'bg_color': '#FFF2CC', 'border': 1})
        total_format = workbook.add_format({'bold': True, 'bg_color': '#C6E0B4', 'border': 1})
        sheet.merge_range('A1:P1', 'Milk Given Producer Count Report', title_format)
        headers = ["SL", "CC Name", "CC Code", "Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec","Total"]
        for col, header in enumerate(headers):
            sheet.write(1, col, header, header_format)

        row = 2
        sl = 1
        grand_totals = [0]*12

        for region, areas in data.items():
            region_totals = [0]*12
            for area, ccs in areas.items():
                area_totals = [0]*12
                for cc, month_data in ccs.items():
                    month_counts = [len(month_data.get(m, [])) for m in range(1, 13)]
                    year_total = sum(month_counts)

                    cc_record = self.env['res.company'].search([('name', '=', cc), ('is_chilling_center', '=', True)], limit=1)

                    sheet.write(row, 0, sl)
                    sheet.write(row, 1, cc)
                    sheet.write(row, 2, cc_record.cc_code or "")
                    for col, val in enumerate(month_counts, start=3):
                        sheet.write(row, col, val)
                    sheet.write(row, 15, year_total)
                    sl += 1
                    row += 1

                    area_totals = [a+b for a,b in zip(area_totals, month_counts)]

                sheet.write(row, 1, f"{area} Area", area_format)
                for col, val in enumerate(area_totals, start=3):
                    sheet.write(row, col, val, area_format)
                sheet.write(row, 15, sum(area_totals), area_format)
                row += 1

                region_totals = [r+a for r,a in zip(region_totals, area_totals)]

            sheet.write(row, 1, f"{region} Region", region_format)
            for col, val in enumerate(region_totals, start=3):
                sheet.write(row, col, val, region_format)
            sheet.write(row, 15, sum(region_totals), region_format)
            row += 1

            grand_totals = [g+r for g,r in zip(grand_totals, region_totals)]

        sheet.write(row, 1, "Grand Total", total_format)
        for col, val in enumerate(grand_totals, start=3):
            sheet.write(row, col, val, total_format)
        sheet.write(row, 15, sum(grand_totals), total_format)

        workbook.close()
        output.seek(0)
        file_data = base64.b64encode(output.read())

        attachment = self.env['ir.attachment'].create({
            'name': 'milk_given_producer_count.xlsx',
            'type': 'binary',
            'datas': file_data,
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f"/web/content/{attachment.id}?download=true",
            'target': 'self',
        }
