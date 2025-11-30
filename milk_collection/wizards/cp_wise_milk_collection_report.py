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

        # Get head office company
        head_office = self.env['res.company'].sudo().search([
            ('is_head_office', '=', True)
        ], limit=1)

        if not head_office:
            raise UserError("No Head Office company found!")

        start_date = self.from_date
        end_date = self.to_date
        date_list = [start_date + timedelta(days=x) for x in range((end_date - start_date).days + 1)]

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('CP Wise Milk Collection')

        # --- Formats ---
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

        header_fmt = workbook.add_format(
            {'bold': True, 'align': 'center', 'valign': 'vcenter', 'border': 1, 'bg_color': '#4F81BD', 'font_color': 'white'})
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

        # Calculate total columns
        total_columns = 3 + len(date_list) + 1  # SL No + CC + CP + dates + Total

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
                         "CP Wise Milk Collection Report", title_format)
        sheet.set_row(row_index, 25)
        row_index += 1

        # Write Date Range (Row 3)
        date_range_text = f"Date Range: {start_date.strftime('%d-%b-%Y')} to {end_date.strftime('%d-%b-%Y')}"
        sheet.merge_range(row_index, 0, row_index, total_columns - 1,
                         date_range_text, date_range_format)
        sheet.set_row(row_index, 20)
        row_index += 1

        # --- Headers (Row 4 and 5) ---
        sheet.write(row_index, 0, "SL No", header_fmt)
        sheet.write(row_index, 1, "Chilling Center", header_fmt)
        sheet.write(row_index, 2, "Collection Point", header_fmt)
        sheet.merge_range(row_index, 3, row_index, 3 + len(date_list) - 1, "Milk Quantity", header_fmt)
        sheet.write(row_index, 3 + len(date_list), "Total", header_fmt)
        sheet.set_row(row_index, 30)
        row_index += 1

        # Date headers (Row 5)
        for col, d in enumerate(date_list, start=3):
            sheet.write(row_index, col, d.strftime("%d-%b"), header_fmt)
        row_index += 1

        # --- Data rows ---
        row = row_index
        sl = 1
        grand_total_sum = 0.0

        for region in self.region_ids:
            sheet.write(row, 1, f"Region: {region.name}", region_total_fmt)
            row += 1
            region_total = 0.0

            areas = self.area_ids.filtered(lambda a: a.region_id == region) or self.env['area.area'].search(
                [('region_id', '=', region.id)])
            for area in areas:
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