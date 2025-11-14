from odoo import models, fields, api, _
from odoo.exceptions import UserError
import io
import base64
import xlsxwriter


class MilkRejectionReportWizard(models.TransientModel):
    _name = 'milk.rejection.report.wizard'
    _description = 'Milk Rejection Report Wizard'

    region_id = fields.Many2one('region.region', string="Region", required=True)
    area_ids = fields.Many2many('area.area', string="Areas", required=True)
    chilling_center_ids = fields.Many2many(
        'res.company', string="Chilling Centers",
        domain="[('is_chilling_center', '=', True)]"
    )
    start_date = fields.Date(string="Start Date")
    end_date = fields.Date(string="End Date")
    date = fields.Date(string="Up To Date", required=True, default=fields.Date.context_today)

    @api.onchange('region_id')
    def _onchange_region(self):
        if self.region_id:
            return {'domain': {'area_ids': [('region_id', '=', self.region_id.id)]}}
        return {'domain': {'area_ids': []}}

    @api.onchange('area_ids')
    def _onchange_area(self):
        if self.area_ids:
            return {
                'domain': {'chilling_center_ids': [
                    ('area_id', 'in', self.area_ids.ids),
                    ('is_chilling_center', '=', True)
                ]}
            }
        return {'domain': {'chilling_center_ids': []}}

    def action_download_report(self):
        # Build domain
        domain = [('state', '=', 'confirm')]
        if self.start_date and self.end_date:
            domain.append(('date', '>=', self.start_date))
            domain.append(('date', '<=', self.end_date))
        else:
            domain.append(('date', '<=', self.date))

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

        # Formats
        group_header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter', 'font_size': 13
        })
        sub_header_format = workbook.add_format({
            'align': 'center', 'valign': 'vcenter', 'italic': True
        })
        header_fmt = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1, 'fg_color': '#D9E1F2'
        })
        cell_fmt = workbook.add_format({'border': 1, 'align': 'center', 'valign': 'vcenter'})
        float_fmt = workbook.add_format({
            'border': 1, 'align': 'center', 'valign': 'vcenter',
            'num_format': '0.00'
        })

        total_fmt = workbook.add_format({'bold': True, 'border': 1, 'align': 'right', 'valign': 'vcenter', 'fg_color': '#FCE4D6', 'num_format': '0.00'})

        # Set column width
        sheet.set_column('A:R', 15)

        # Head Office info
        head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)
        if not head_office:
            raise UserError("No Head Office company found!")

        # Header: Head Office name + address
        sheet.merge_range("A1:R1", head_office.name or "", group_header_format)
        address_parts = [
            head_office.street or "",
            head_office.street2 or "",
            head_office.city or "",
            head_office.state_id.name or ""
        ]
        address = ", ".join([p for p in address_parts if p])
        sheet.merge_range("A2:R2", address or "", sub_header_format)

        # Report title
        sheet.merge_range("A3:R3", "Milk Rejection Report", group_header_format)

        # Time range
        if self.start_date and self.end_date:
            sheet.merge_range("A4:R4", f"Period: {self.start_date} to {self.end_date}", sub_header_format)
        else:
            sheet.merge_range("A4:R4", f"Up to Date: {self.date}", sub_header_format)

        # Headers
        headers = [
            "S.No.", "CC Name", "CC Code", "CP", "Producer Name", "Producer Code", "Producer Type",
            "Rejection Date", "Fat (%)", "CLR (%)", "SNF", "Acidity", "Temp",
            "Quantity (Ltrs)", "Reason"
        ]
        for col, header in enumerate(headers):
            sheet.write(5, col, header, header_fmt)

        # Data
        row, serial = 6, 1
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
                        snf = (rec.fat / 5.0) + (rec.clr / 4.0) + 0.14 if rec.fat and rec.clr else 0
                        cc_code = rec.producer_id.company_id.cc_code or ""
                        cp_name = rec.collection_point_id.name or ''
                        producer_type = ''
                        if rec.producer_id:
                            if getattr(rec.producer_id, 'is_farmer', False):
                                producer_type = 'Farmer'
                            elif getattr(rec.producer_id, 'is_society_manager', False):
                                producer_type = 'Society Manager'

                        sheet.write(row, 0, serial, cell_fmt)
                        sheet.write(row, 1, cc, cell_fmt)
                        sheet.write(row, 2, cc_code, cell_fmt)
                        sheet.write(row, 3, cp_name, cell_fmt)
                        sheet.write(row, 4, rec.producer_id.name or '', cell_fmt)
                        sheet.write(row, 5, rec.producer_code or '', cell_fmt)
                        sheet.write(row, 6, producer_type, cell_fmt)
                        sheet.write(row, 7, str(rec.date) or '', cell_fmt)
                        sheet.write(row, 8, rec.fat or 0, float_fmt)
                        sheet.write(row, 9, rec.clr or 0, float_fmt)
                        sheet.write(row, 10, round(snf, 2), float_fmt)
                        sheet.write(row, 11, '', cell_fmt)
                        sheet.write(row, 12, '', cell_fmt)
                        sheet.write(row, 13, rec.quantity or 0, float_fmt)
                        sheet.write(row, 14, dict(rec._fields['reason'].selection).get(rec.reason, '') or '', cell_fmt)

                        cc_total += rec.quantity
                        row += 1
                        serial += 1

                    # CC total
                    sheet.write(row, 1, f"CC Total {cc}", total_fmt)
                    sheet.write(row, 12, cc_total, total_fmt)
                    row += 1
                    area_total += cc_total

                # Area total
                sheet.write(row, 1, f"Area {area}", total_fmt)
                sheet.write(row, 12, area_total, total_fmt)
                row += 1
                region_total += area_total

            # Region total
            sheet.write(row, 1, f"Region {region}", total_fmt)
            sheet.write(row, 12, region_total, total_fmt)
            row += 1
            grand_total += region_total

        # Grand total
        sheet.write(row, 1, "Grand Total", total_fmt)
        sheet.write(row, 12, grand_total, total_fmt)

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
