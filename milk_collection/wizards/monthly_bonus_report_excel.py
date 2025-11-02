from odoo import models, fields, _
from odoo.exceptions import UserError
import io
import base64
import xlsxwriter


class MilkCollectionBonusReportWizard(models.TransientModel):
    _name = 'milk.collection.bonus.report.wizard'
    _description = 'Milk Collection Bonus Report Wizard'

    from_date = fields.Date(string="From Date", required=True)
    to_date = fields.Date(string="To Date", required=True)
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center")

    def action_export_excel(self):
        domain = [
            ('date', '>=', self.from_date),
            ('date', '<=', self.to_date),
            ('state', '=', 'complete')
        ]
        if self.chilling_center_id:
            domain.append(('chilling_center_id', '=', self.chilling_center_id.id))

        collections = self.env['milk.collection'].search(domain, order='chilling_center_id')
        if not collections:
            raise UserError(_("No milk collection records found for the selected criteria."))

        # Initialize Excel
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Bonus Report')

        # Formats
        title_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'font_size': 14, 'bg_color': '#D9E1F2', 'border': 1
        })
        header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'bg_color': '#BDD7EE', 'border': 1
        })
        cell_format = workbook.add_format({
            'align': 'center', 'valign': 'vcenter', 'border': 1
        })
        subtotal_format = workbook.add_format({
            'bold': True, 'bg_color': '#E2EFDA', 'align': 'right', 'border': 1
        })
        grand_total_format = workbook.add_format({
            'bold': True, 'bg_color': '#FFD966', 'align': 'right', 'border': 1
        })

        # Title
        sheet.merge_range('A1:H1', f"Milk Collection Bonus Report ({self.from_date} to {self.to_date})", title_format)

        # Headers
        headers = ['CC CODE', 'CC NAME', 'CP CODE', 'CP NAME', 'Producer CODE', 'Producer NAME', 'QUANTITY', 'BONUS AMT']
        for col, header in enumerate(headers):
            sheet.write(2, col, header, header_format)

        row = 3
        current_cc = None
        cc_qty_total = 0
        cc_bonus_total = 0
        grand_qty_total = 0
        grand_bonus_total = 0

        for coll in collections:
            cc = coll.chilling_center_id
            if current_cc and cc != current_cc:
                # Write subtotal row
                sheet.merge_range(row, 0, row, 5, f"Subtotal for {current_cc.name}", subtotal_format)
                sheet.write(row, 6, cc_qty_total, subtotal_format)
                sheet.write(row, 7, cc_bonus_total, subtotal_format)
                row += 1
                cc_qty_total = 0
                cc_bonus_total = 0

            current_cc = cc

            for line in coll.milk_collection_line_ids:
                sheet.write(row, 0, str(coll.chilling_center_id.id) or '', cell_format)
                sheet.write(row, 1, coll.chilling_center_id.name or '', cell_format)
                sheet.write(row, 2, coll.warehouse_id.code or '', cell_format)
                sheet.write(row, 3, coll.warehouse_id.name or '', cell_format)
                sheet.write(row, 4, line.producer_code or '', cell_format)
                sheet.write(row, 5, line.partner_id.name or '', cell_format)
                sheet.write(row, 6, line.quantity or 0, cell_format)
                sheet.write(row, 7, line.bonus_amount or 0, cell_format)

                cc_qty_total += line.quantity or 0
                cc_bonus_total += line.bonus_amount or 0
                grand_qty_total += line.quantity or 0
                grand_bonus_total += line.bonus_amount or 0
                row += 1

        # Last chilling center subtotal
        if current_cc:
            sheet.merge_range(row, 0, row, 5, f"Subtotal for {current_cc.name}", subtotal_format)
            sheet.write(row, 6, cc_qty_total, subtotal_format)
            sheet.write(row, 7, cc_bonus_total, subtotal_format)
            row += 2

        # Grand Total
        sheet.merge_range(row, 0, row, 5, "Grand Total", grand_total_format)
        sheet.write(row, 6, grand_qty_total, grand_total_format)
        sheet.write(row, 7, grand_bonus_total, grand_total_format)

        sheet.set_column('A:H', 18)
        workbook.close()
        output.seek(0)
        file_data = output.read()

        # Create attachment
        attachment = self.env['ir.attachment'].create({
            'name': f'milk_bonus_report_{self.from_date}_{self.to_date}.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(file_data),
            'res_model': 'milk.collection.bonus.report.wizard',
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }
