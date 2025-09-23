from odoo import models, fields, api, _
import io
import base64
import xlsxwriter


class MilkRejectionReportWizard(models.TransientModel):
    _name = 'milk.rejection.report.wizard'
    _description = 'Milk Rejection Report Wizard'

    region_id = fields.Many2one('region.region', string="Region", required=True)
    area_ids = fields.Many2many('area.area', string="Areas", required=True)
    chilling_center_ids = fields.Many2many('res.company', string="Chilling Centers",
                                           domain="[('is_chilling_center', '=', True)]")
    date = fields.Date(string="Up To Date", required=True, default=fields.Date.context_today)

    @api.onchange('region_id')
    def _onchange_region(self):
        if self.region_id:
            return {
                'domain': {'area_ids': [('region_id', '=', self.region_id.id)]}
            }
        return {'domain': {'area_ids': []}}

    @api.onchange('area_ids')
    def _onchange_area(self):
        if self.area_ids:
            return {
                'domain': {'chilling_center_ids': [('area_id', 'in', self.area_ids.ids),
                                                   ('is_chilling_center', '=', True)]}
            }
        return {'domain': {'chilling_center_ids': []}}

    def action_download_report(self):
        # Build domain
        domain = [('state', '=', 'confirm'), ('date', '<=', self.date)]
        if self.region_id:
            domain.append(('region_id', '=', self.region_id.id))
        if self.area_ids:
            domain.append(('area_id', 'in', self.area_ids.ids))

        if self.chilling_center_ids:
            domain.append(('chilling_center_id', 'in', self.chilling_center_ids.ids))

        records = self.env['milk.rejection'].search(domain, order="region_id, area_id, chilling_center_id, date")

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet("Milk Rejection Report")

        header_fmt = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter',
                                          'border': 1, 'fg_color': '#D9E1F2'})
        cell_fmt = workbook.add_format({'border': 1, 'align': 'center', 'valign': 'vcenter'})
        total_fmt = workbook.add_format({'bold': True, 'border': 1, 'align': 'center', 'fg_color': '#FCE4D6'})

        headers = [
            "S.No.", "CC Name", "Producer Name", "Producer Code", "Rejection Date",
            "Fat (%)", "CLR (%)", "Quantity (Ltrs)", "Reason"
        ]
        for col, header in enumerate(headers):
            sheet.write(0, col, header, header_fmt)
            sheet.set_column(col, col, 20)

        row, serial = 1, 1
        grand_total = 0
        grouped = {}
        for rec in records:
            region = rec.region_id.name or ""
            area = rec.area_id.name or ""
            cc = rec.chilling_center_id.name or ""
            grouped.setdefault(region, {}).setdefault(area, {}).setdefault(cc, []).append(rec)

        for region, areas in grouped.items():
            region_total = 0
            for area, ccs in areas.items():
                area_total = 0
                for cc, recs in ccs.items():
                    cc_total = 0
                    for rec in recs:
                        sheet.write(row, 0, serial, cell_fmt)
                        sheet.write(row, 1, cc, cell_fmt)
                        sheet.write(row, 2, rec.producer_id.name or '', cell_fmt)
                        sheet.write(row, 3, rec.producer_code or '', cell_fmt)
                        sheet.write(row, 4, str(rec.date) or '', cell_fmt)
                        sheet.write(row, 5, rec.fat or 0, cell_fmt)
                        sheet.write(row, 6, rec.clr or 0, cell_fmt)
                        sheet.write(row, 7, rec.quantity or 0, cell_fmt)
                        sheet.write(row, 8, dict(rec._fields['reason'].selection).get(rec.reason, '') or '', cell_fmt)
                        row += 1
                        serial += 1
                        cc_total += rec.quantity

                    # CC Total
                    sheet.write(row, 1, f"CC Total {cc}", total_fmt)
                    sheet.write(row, 7, cc_total, total_fmt)
                    row += 1
                    area_total += cc_total

                # Area Total
                sheet.write(row, 1, f"Area {area}", total_fmt)
                sheet.write(row, 7, area_total, total_fmt)
                row += 1
                region_total += area_total

            # Region Total
            sheet.write(row, 1, f"Region {region}", total_fmt)
            sheet.write(row, 7, region_total, total_fmt)
            row += 1
            grand_total += region_total

        # Grand Total
        sheet.write(row, 1, "Grand Total", total_fmt)
        sheet.write(row, 7, grand_total, total_fmt)

        workbook.close()
        output.seek(0)
        file_data = base64.b64encode(output.read())

        attachment = self.env['ir.attachment'].create({
            'name': 'milk_rejection_report.xlsx',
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
