from odoo import models, fields, _
from odoo.exceptions import UserError
import io
import base64
import xlsxwriter
from datetime import timedelta

class CpWiseMilkCollectionReportWizard(models.TransientModel):
    _name = "milk.collection.report.wizard"
    _description = "CP Wise Milk Collection Report Wizard"

    from_date = fields.Date(string="From Date", required=True)
    to_date = fields.Date(string="To Date", required=True)
    region_ids = fields.Many2many('region.region', string="Region", required=True)
    area_ids = fields.Many2many('area.area', string="Area")
    cc_ids = fields.Many2many('res.company', string="Chilling Centers",
                              domain=[('is_chilling_center', '=', True)])
    cp_ids = fields.Many2many('stock.warehouse', string="Collection Points")

    def action_generate_report(self):
        if self.from_date > self.to_date:
            raise UserError(_("From Date cannot be greater than To Date"))

        start_date = self.from_date
        end_date = self.to_date
        date_list = [start_date + timedelta(days=x) for x in range((end_date - start_date).days + 1)]

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('CP Wise Milk Collection')

        # --- Formats ---
        title_fmt = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter', 'font_size': 14})
        header_fmt = workbook.add_format(
            {'bold': True, 'align': 'center', 'valign': 'vcenter', 'border': 1, 'bg_color': '#D9E1F2'})
        cell_fmt = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'border': 1})
        num_fmt = workbook.add_format({'num_format': '#,##0.00', 'align': 'center', 'border': 1})
        area_name_fmt = workbook.add_format({
            'bold': True,
            'align': 'left',
            'valign': 'vcenter',
            'bg_color': '#D9D9D9',
            'border': 1
        })

        area_total_fmt = workbook.add_format(
            {'bold': True, 'align': 'right', 'valign': 'vcenter', 'bg_color': '#FCE4D6', 'border': 1})
        region_total_fmt = workbook.add_format(
            {'bold': True, 'align': 'right', 'valign': 'vcenter', 'bg_color': '#FFD966', 'border': 1})
        grand_total_fmt = workbook.add_format(
            {'bold': True, 'align': 'right', 'valign': 'vcenter', 'bg_color': '#FFFF00', 'border': 1})

        # --- Titles ---
        sheet.merge_range(0, 0, 0, 3 + len(date_list), "CP Wise Milk Collection Report", title_fmt)
        sheet.merge_range(1, 0, 1, 3 + len(date_list), f"Month: {start_date.strftime('%B %Y')}", title_fmt)

        sheet.write(2, 0, "SL No", header_fmt)
        sheet.write(2, 1, "Chilling Center", header_fmt)
        sheet.write(2, 2, "Collection Point", header_fmt)
        sheet.merge_range(2, 3, 2, 3 + len(date_list) - 1, "Milk Quantity", header_fmt)
        sheet.write(2, 3 + len(date_list), "Total", header_fmt)

        for col, d in enumerate(date_list, start=3):
            sheet.write(3, col, d.strftime("%d-%b"), header_fmt)

        row = 4
        sl = 1
        grand_total_sum = 0.0

        for region in self.region_ids:
            sheet.write(row, 1, f"Region: {region.name}", region_total_fmt)
            row += 1
            region_total = 0.0

            areas = self.area_ids.filtered(lambda a: a.region_id == region) or self.env['area.area'].search(
                [('region_id', '=', region.id)])
            for area in areas:
                # sheet.write(row, 1, f"Area: {area.name}", area_total_fmt)
                sheet.write(row, 1, f"Area: {area.name}", area_name_fmt)
                row += 1
                area_total = 0.0

                # Chilling Centers: filter selected or all under area
                ccs = self.cc_ids.filtered(lambda c: c in area.chilling_center_ids) or area.chilling_center_ids
                for cc in ccs:
                    if self.cp_ids:
                        cps = self.cp_ids
                    else:
                        cps = self.env['stock.warehouse'].search([
                            ('id', 'in', self.env['milk.collection.line'].search([
                                ('milk_collection_id.date', '>=', start_date),
                                ('milk_collection_id.date', '<=', end_date),
                                ('milk_collection_id.region_id', '=', region.id),
                                ('milk_collection_id.area_id', '=', area.id),
                                ('milk_collection_id.chilling_center_id', '=', cc.id),
                            ]).mapped('milk_collection_id.warehouse_id').ids)
                        ])

                    for cp in cps:
                        domain = [
                            ('milk_collection_id.date', '>=', start_date),
                            ('milk_collection_id.date', '<=', end_date),
                            ('state', '=', 'complete'),
                            ('milk_collection_id.region_id', '=', region.id),
                            ('milk_collection_id.area_id', '=', area.id),
                            ('milk_collection_id.chilling_center_id', '=', cc.id),
                            ('milk_collection_id.warehouse_id', '=', cp.id),
                        ]
                        lines = self.env['milk.collection.line'].search(domain)
                        if not lines:
                            continue

                        # Write row
                        sheet.write(row, 0, sl, cell_fmt)
                        sheet.write(row, 1, cc.name, cell_fmt)
                        sheet.write(row, 2, cp.name, cell_fmt)

                        line_total = 0.0
                        for col, d in enumerate(date_list, start=3):
                            qty = sum(l.quantity for l in lines.filtered(lambda l: l.collection_date == d))
                            sheet.write(row, col, qty, num_fmt)
                            line_total += qty
                        sheet.write(row, 3 + len(date_list), line_total, num_fmt)

                        row += 1
                        sl += 1
                        area_total += line_total

                # Area total row
                sheet.write(row, 2, f"{area.name} Total", area_total_fmt)
                sheet.write(row, 3 + len(date_list), area_total, area_total_fmt)
                row += 1
                region_total += area_total

            # Region total row
            sheet.write(row, 1, f"{region.name} Total", region_total_fmt)
            sheet.write(row, 3 + len(date_list), region_total, region_total_fmt)
            row += 2
            grand_total_sum += region_total

        # Grand Total
        sheet.write(row, 1, "Grand Total", grand_total_fmt)
        sheet.write(row, 3 + len(date_list), grand_total_sum, grand_total_fmt)

        sheet.set_column(0, 3 + len(date_list), 18)
        workbook.close()
        output.seek(0)

        attachment = self.env['ir.attachment'].create({
            'name': f'cp_wise_milk_collection_{start_date}_{end_date}.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(output.read()),
            'res_model': 'milk.collection.report.wizard',
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }

