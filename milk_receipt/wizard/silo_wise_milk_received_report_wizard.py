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

    def write_sheet_by_silo_wise(self, rec, row, sheet, workbook):
        """Write details sheet row by silo wise"""
        (
            header_format, sub_header_format, silo_header_format, date_header_format,
            cell_format, cell_3_decimal, bold_3_decimal, bold_format
         ) = self.initial_header_formate(workbook)

        weight = rec.weight or 1
        factory_weight = rec.adjusted_factory_weight or 1

        # Pre calculations
        d_fat_avg = (rec.cc_fat / rec.weight) * 100 if rec.weight else 0
        d_snf_avg = (rec.cc_snf / rec.weight) * 100 if rec.weight else 0
        f_fat_avg = (rec.factory_fat / rec.adjusted_factory_weight) * 100 if rec.adjusted_factory_weight else 0
        f_snf_avg = (rec.factory_snf / rec.adjusted_factory_weight) * 100 if rec.adjusted_factory_weight else 0

        # Variations
        v_qty_l = rec.weight_ltr - rec.adjusted_factory_weight_lts
        v_qty_kg = rec.weight - rec.adjusted_factory_weight
        v_fatkg = rec.cc_fat - rec.factory_fat
        v_snfkg = rec.cc_snf - rec.factory_snf
        v_fat_avg = d_fat_avg - f_fat_avg
        v_snf_avg = d_snf_avg - f_snf_avg

        # DATA MATRIX (21 columns)
        data_row = [
            rec.date.strftime('%d-%m-%Y'),
            rec.silo_id.name or "",
            "",

            # Dispatch
            rec.weight_ltr, rec.weight, d_fat_avg, d_snf_avg, rec.cc_fat, rec.cc_snf,

            # Factory
            rec.adjusted_factory_weight_lts, rec.adjusted_factory_weight, f_fat_avg,
            f_snf_avg, rec.factory_fat, rec.factory_snf,

            # Variation
            v_qty_l, v_qty_kg, v_fat_avg, v_snf_avg, v_fatkg, v_snfkg,
        ]

        # === WRITE DETAIL ROW using loop ===
        for col, value in enumerate(data_row):
            fmt = cell_3_decimal if isinstance(value, (int, float)) and col > 2 else cell_format
            sheet.write(row, col, value, fmt)

        return row + 1

    def generate_xlsx_report(self, records, sheet, workbook):
        (
            header_format, sub_header_format, silo_header_format, date_header_format,
            cell_format, cell_3_decimal, bold_3_decimal, bold_format
        ) = self.initial_header_formate(workbook)

        # === COLUMN HEADERS ===
        headers = [
            "Date", "Silo Id", "Department",
            "Qty (Ltr)", "Qty (Kg)", "Avg.Fat%", "Avg.Snf%", "Fat (Kg)", "Snf (Kg)",
            "Qty (Ltr)", "Qty (Kg)", "Avg.Fat%", "Avg.Snf%", "Fat (Kg)", "Snf (Kg)",
            "Qty (Ltr)", "Qty (Kg)", "Avg.Fat%", "Avg.Snf%", "Fat (Kg)", "Snf (Kg)",
        ]

        # === MERGED GROUP HEADERS ===
        sheet.merge_range(0, 0, 0, len(headers) - 1, "Silo Wise Milk Received", header_format)
        sheet.merge_range(2, 3, 2, 8, "Milk Dispatch From Chilling Centre", sub_header_format)
        sheet.merge_range(2, 9, 2, 14, "Milk Received at Factory", sub_header_format)
        sheet.merge_range(2, 15, 2, 20, "Variation", sub_header_format)

        for col, header in enumerate(headers):
            sheet.write(3, col, header, header_format)
        row = 4

        # === GROUP BY SILO → DATE ===
        silo_groups = {}
        for rec in records:
            silo_groups.setdefault(rec.silo_id.id, {}).setdefault(rec.date.strftime('%d-%m-%Y'), []).append(rec)

        # === WRITE DATA ===
        for silo_id, date_group in silo_groups.items():
            silo_name = self.env['silo.management'].browse(silo_id).name
            sheet.merge_range(row, 0, row, 20, f"Silo: {silo_name}", silo_header_format)
            row += 1

            subtotal = self._init_subtotal_dict()

            for date_key in sorted(date_group.keys()):
                sheet.merge_range(row, 0, row, 20, f"Date: {date_key}", date_header_format)
                row += 1

                for rec in sorted(date_group[date_key], key=lambda x: x.date):
                    self.get_subtotal_by_silo(rec, subtotal)
                    row = self.write_sheet_by_silo_wise(rec, row, sheet, workbook)

            # === SUBTOTAL ROW ===

            def wavg(total, qty):
                return (total / qty * 100) if qty else 0

            subtotal_data = [
                subtotal['d_qty_l'], subtotal['d_qty_kg'],
                wavg(subtotal['d_fat_total'], subtotal['d_qty_kg']),
                wavg(subtotal['d_snf_total'], subtotal['d_qty_kg']),
                subtotal['d_fat_total'], subtotal['d_snf_total'],

                subtotal['f_qty_l'], subtotal['f_qty_kg'],
                wavg(subtotal['f_fat_total'], subtotal['f_qty_kg']),
                wavg(subtotal['f_snf_total'], subtotal['f_qty_kg']),
                subtotal['f_fat_total'], subtotal['f_snf_total'],

                subtotal['v_qty_l'], subtotal['v_qty_kg'],
                wavg(subtotal['v_fat_total'], subtotal['v_qty_kg']),
                wavg(subtotal['v_snf_total'], subtotal['v_qty_kg']),
                subtotal['v_fat_total'], subtotal['v_snf_total'],
            ]

            sheet.write(row, 0, "Sub Total", bold_format)
            sheet.write(row, 1, f"{silo_name}", bold_format)

            col = 3
            for value in subtotal_data:
                sheet.write(row, col, value, bold_3_decimal)
                col += 1
            row += 2

    def _init_subtotal_dict(self):
        """Subtotal Initial fields with value 0"""
        return {k: 0 for k in [
            'd_qty_l', 'd_qty_kg', 'd_fat_total', 'd_snf_total',
            'f_qty_l', 'f_qty_kg', 'f_fat_total', 'f_snf_total',
            'v_qty_l', 'v_qty_kg', 'v_fat_total', 'v_snf_total',
        ]}

    def initial_header_formate(self, workbook):
        """Common cell Formate define"""
        def fmt(**kwargs):
            return workbook.add_format(kwargs)

        return (
            fmt(bold=True, align='center', valign='vcenter', border=1, bg_color='#D9E1F2'),
            fmt(bold=True, align='center', valign='vcenter', border=1, bg_color='#BDD7EE'),
            fmt(bold=True, align='left', valign='vcenter', font_size=12, bg_color='#FCE4D6'),
            fmt(bold=True, align='left', valign='vcenter', font_size=11, bg_color='#E2EFDA'),
            fmt(border=1),
            fmt(border=1, num_format='#,##0.000'),
            fmt(border=1, bold=True, num_format='#,##0.000'),
            fmt(border=1, bold=True),
        )

    @staticmethod
    def get_subtotal_by_silo(rec, subtotal):
        """Calculate subtotal value for same silo and date"""
        # Dispatch totals
        subtotal['d_qty_l'] += rec.weight_ltr
        subtotal['d_qty_kg'] += rec.weight
        subtotal['d_fat_total'] += rec.cc_fat
        subtotal['d_snf_total'] += rec.cc_snf

        # Factory
        subtotal['f_qty_l'] += rec.adjusted_factory_weight_lts
        subtotal['f_qty_kg'] += rec.adjusted_factory_weight
        subtotal['f_fat_total'] += rec.factory_fat
        subtotal['f_snf_total'] += rec.factory_snf

        # Variations
        subtotal['v_qty_l'] += rec.weight_ltr - rec.adjusted_factory_weight_lts
        subtotal['v_qty_kg'] += rec.weight - rec.adjusted_factory_weight
        subtotal['v_fat_total'] += rec.cc_fat - rec.factory_fat
        subtotal['v_snf_total'] += rec.cc_snf - rec.factory_snf
