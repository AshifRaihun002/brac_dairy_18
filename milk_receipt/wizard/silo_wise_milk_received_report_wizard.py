import io
import base64
import xlsxwriter
from datetime import datetime
from odoo import models, fields, api


class SiloWiseMilkReceivedWizard(models.TransientModel):
    _name = 'silo.wise.milk.received.wizard'
    _description = 'Silo Wise Milk Received Wizard'

    start_date = fields.Date(string="Start Date")
    end_date = fields.Date(string="End Date")
    unload_qc_ids = fields.Many2many('unloading.adjusted.values', string='Unload QC')
    silo_ids = fields.Many2many('silo.management', string="Destination Silo")
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

    def get_report_data(self):
        self.ensure_one()
        domain = []
        if self.start_date and self.end_date:
            domain.extend([('date', '>=', self.start_date), ('date', '<=', self.end_date)])
        if self.silo_ids:
            domain.append(('silo_id', 'in', self.silo_ids.ids))
        if self.unload_qc_ids:
            domain.append(('id', 'in', self.unload_qc_ids.ids))
        return self.env['unloading.adjusted.values'].search(domain)

    def print_xl(self):
        """Generate the XLSX report and return it."""
        records = self.get_report_data()
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Silo Wise Milk Received')

        self.generate_xlsx_report(records, sheet, workbook)
        workbook.close()
        output.seek(0)

        attachment_id = self.env['ir.attachment'].sudo().create({
            'name': f"Silo Wise Milk Received_{fields.Date.today()}.xlsx",
            'datas': base64.encodebytes(output.getvalue())
        })

        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment_id.id}",
            "target": "download",
        }

    def generate_xlsx_report(self, records, sheet, workbook):

        # === STYLES ===
        header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1, 'bg_color': '#D9E1F2'
        })

        sub_header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1, 'bg_color': '#BDD7EE'
        })

        silo_header_format = workbook.add_format({
            'bold': True, 'align': 'left', 'valign': 'vcenter',
            'font_size': 12, 'bg_color': '#FCE4D6'
        })

        date_header_format = workbook.add_format({
            'bold': True, 'align': 'left', 'valign': 'vcenter',
            'font_size': 11, 'bg_color': '#E2EFDA'
        })

        cell_format = workbook.add_format({'border': 1})
        cell_3_decimal = workbook.add_format({'border': 1, 'num_format': '#,##0.000'})
        bold_3_decimal = workbook.add_format({'border': 1, 'bold': True, 'num_format': '#,##0.000'})
        bold_format = workbook.add_format({'border': 1, 'bold': True})

        # === COLUMN HEADERS ===
        headers = [
            "Date", "Silo Id", "Department",
            "Qty (Ltr)", "Qty (Kg)", "Avg.Fat%", "Avg.Snf%", "Fat (Kg)", "Snf (Kg)",
            "Qty (Ltr)", "Qty (Kg)", "Avg.Fat%", "Avg.Snf%", "Fat (Kg)", "Snf (Kg)",
            "Qty (Ltr)", "Qty (Kg)", "Avg.Fat%", "Avg.Snf%", "Fat (Kg)", "Snf (Kg)",
        ]

        # === MERGED GROUP HEADERS ===
        sheet.merge_range(0, 0, 0, len(headers)-1, "Silo Wise Milk Received", header_format)
        sheet.merge_range(2, 3, 2, 8, "Milk Dispatch From Chilling Centre", sub_header_format)
        sheet.merge_range(2, 9, 2, 14, "Milk Received at Factory", sub_header_format)
        sheet.merge_range(2, 15, 2, 20, "Variation", sub_header_format)

        for col, header in enumerate(headers):
            sheet.write(3, col, header, header_format)

        row = 4

        # === GROUP BY SILO → DATE ===
        silo_groups = {}
        for rec in records:
            silo = rec.silo_id.id
            date_key = rec.date
            silo_groups.setdefault(silo, {}).setdefault(date_key, []).append(rec)

        # === WRITE DATA ===
        for silo_id, date_group in silo_groups.items():
            silo_name = self.env['silo.management'].browse(silo_id).name
            sheet.merge_range(row, 0, row, 20, f"Silo: {silo_name}", silo_header_format)
            row += 1

            subtotal = self._init_subtotal_dict()

            for date_key in sorted(date_group.keys()):
                sheet.merge_range(row, 0, row, 20, f"Date: {date_key.strftime('%d-%m-%Y')}", date_header_format)
                row += 1

                for rec in sorted(date_group[date_key], key=lambda x: x.date):
                    self.get_subtotal_by_silo(rec, subtotal)

                    weight = rec.weight or 1
                    factory_weight = rec.adjusted_factory_weight or 1

                    # Pre calculations
                    d_fat_avg = (rec.cc_fat / weight) * 100
                    d_snf_avg = (rec.cc_snf / weight) * 100
                    f_fat_avg = (rec.factory_fat / factory_weight) * 100
                    f_snf_avg = (rec.factory_snf / factory_weight) * 100

                    v_qty_l = rec.weight_ltr - rec.adjusted_factory_weight_lts
                    v_qty_kg = rec.weight - rec.adjusted_factory_weight
                    v_fat_avg = d_fat_avg - f_fat_avg
                    v_snf_avg = d_snf_avg - f_snf_avg
                    v_fatkg = rec.cc_fat - rec.factory_fat
                    v_snfkg = rec.cc_snf - rec.factory_snf

                    # === WRITE DETAIL ROW ===
                    sheet.write(row, 0, rec.date.strftime('%d-%m-%Y'), cell_format)
                    sheet.write(row, 1, rec.silo_id.name or "", cell_format)
                    sheet.write(row, 2, "", cell_format)

                    # Dispatch
                    sheet.write(row, 3, rec.weight_ltr, cell_3_decimal)
                    sheet.write(row, 4, rec.weight, cell_3_decimal)
                    sheet.write(row, 5, d_fat_avg, cell_3_decimal)
                    sheet.write(row, 6, d_snf_avg, cell_3_decimal)
                    sheet.write(row, 7, rec.cc_fat, cell_3_decimal)
                    sheet.write(row, 8, rec.cc_snf, cell_3_decimal)

                    # Factory
                    sheet.write(row, 9, rec.adjusted_factory_weight_lts, cell_3_decimal)
                    sheet.write(row, 10, rec.adjusted_factory_weight, cell_3_decimal)
                    sheet.write(row, 11, f_fat_avg, cell_3_decimal)
                    sheet.write(row, 12, f_snf_avg, cell_3_decimal)
                    sheet.write(row, 13, rec.factory_fat, cell_3_decimal)
                    sheet.write(row, 14, rec.factory_snf, cell_3_decimal)

                    # Variation
                    sheet.write(row, 15, v_qty_l, cell_3_decimal)
                    sheet.write(row, 16, v_qty_kg, cell_3_decimal)
                    sheet.write(row, 17, v_fat_avg, cell_3_decimal)
                    sheet.write(row, 18, v_snf_avg, cell_3_decimal)
                    sheet.write(row, 19, v_fatkg, cell_3_decimal)
                    sheet.write(row, 20, v_snfkg, cell_3_decimal)

                    row += 1

            # === SUBTOTAL ROW ===
            sheet.write(row, 0, "Sub Total", bold_format)

            # Dispatch weighted averages
            sheet.write(row, 3, subtotal['d_qty_l'], bold_3_decimal)
            sheet.write(row, 4, subtotal['d_qty_kg'], bold_3_decimal)
            sheet.write(row, 5, (subtotal['d_fat_total'] / subtotal['d_qty_kg']) *100 if subtotal['d_qty_kg'] else 0, bold_3_decimal)
            sheet.write(row, 6, (subtotal['d_snf_total'] / subtotal['d_qty_kg']) *100 if subtotal['d_qty_kg'] else 0, bold_3_decimal)
            sheet.write(row, 7, subtotal['d_fat_total'], bold_3_decimal)
            sheet.write(row, 8, subtotal['d_snf_total'], bold_3_decimal)

            # Factory weighted averages
            sheet.write(row, 9, subtotal['f_qty_l'], bold_3_decimal)
            sheet.write(row, 10, subtotal['f_qty_kg'], bold_3_decimal)
            sheet.write(row, 11, (subtotal['f_fat_total'] / subtotal['f_qty_kg']) *100 if subtotal['f_qty_kg'] else 0, bold_3_decimal)
            sheet.write(row, 12, (subtotal['f_snf_total'] / subtotal['f_qty_kg']) *100 if subtotal['f_qty_kg'] else 0, bold_3_decimal)
            sheet.write(row, 13, subtotal['f_fat_total'], bold_3_decimal)
            sheet.write(row, 14, subtotal['f_snf_total'], bold_3_decimal)

            # Variation weighted averages
            sheet.write(row, 15, subtotal['v_qty_l'], bold_3_decimal)
            sheet.write(row, 16, subtotal['v_qty_kg'], bold_3_decimal)
            sheet.write(row, 17, (subtotal['v_fat_total'] / subtotal['v_qty_kg']) *100 if subtotal['v_qty_kg'] else 0, bold_3_decimal)
            sheet.write(row, 18, (subtotal['v_snf_total'] / subtotal['v_qty_kg']) *100 if subtotal['v_qty_kg'] else 0, bold_3_decimal)
            sheet.write(row, 19, subtotal['v_fat_total'], bold_3_decimal)
            sheet.write(row, 20, subtotal['v_snf_total'], bold_3_decimal)

            row += 2

    def _init_subtotal_dict(self):
        return {
            # Dispatch
            'd_qty_l': 0, 'd_qty_kg': 0, 'd_fat_total': 0, 'd_snf_total': 0,
            # Factory
            'f_qty_l': 0, 'f_qty_kg': 0, 'f_fat_total': 0, 'f_snf_total': 0,
            # Variation
            'v_qty_l': 0, 'v_qty_kg': 0, 'v_fat_total': 0, 'v_snf_total': 0,
        }

    @staticmethod
    def get_subtotal_by_silo(rec, subtotal):
        weight = rec.weight or 1
        factory_weight = rec.adjusted_factory_weight or 1

        # Dispatch totals
        subtotal['d_qty_l'] += rec.weight_ltr
        subtotal['d_qty_kg'] += rec.weight
        subtotal['d_fat_total'] += rec.cc_fat
        subtotal['d_snf_total'] += rec.cc_snf

        # Factory totals
        subtotal['f_qty_l'] += rec.adjusted_factory_weight_lts
        subtotal['f_qty_kg'] += rec.adjusted_factory_weight
        subtotal['f_fat_total'] += rec.factory_fat
        subtotal['f_snf_total'] += rec.factory_snf

        # Variation totals
        v_qty_l = rec.weight_ltr - rec.adjusted_factory_weight_lts
        v_qty_kg = rec.weight - rec.adjusted_factory_weight
        v_fat = rec.cc_fat - rec.factory_fat
        v_snf = rec.cc_snf - rec.factory_snf

        subtotal['v_qty_l'] += v_qty_l
        subtotal['v_qty_kg'] += v_qty_kg
        subtotal['v_fat_total'] += v_fat
        subtotal['v_snf_total'] += v_snf
