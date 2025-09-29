from odoo import models, fields, _
from odoo.exceptions import UserError
import io
import base64
import xlsxwriter


class FatBasedFiltrationReportWizard(models.TransientModel):
    _name = "milk.collection.fat_based.report.wizard"
    _description = "Fat Based Filtration Report Wizard"

    from_date = fields.Date(string="From Date", required=True)
    to_date = fields.Date(string="To Date", required=True)
    fat_from = fields.Float(string="From Fat", required=True)
    fat_to = fields.Float(string="To Fat", required=True)
    cc_ids = fields.Many2many('res.company', string="Chilling Centers",
                              domain=[('is_chilling_center', '=', True)])

    def action_generate_report(self):
        if self.from_date > self.to_date:
            raise UserError(_("From Date cannot be greater than To Date"))
        if self.fat_from > self.fat_to:
            raise UserError(_("From Fat cannot be greater than To Fat"))

        domain = [
            ('collection_date', '>=', self.from_date),
            ('collection_date', '<=', self.to_date),
            ('state', '=', 'complete'),
            ('fat', '>=', self.fat_from),
            ('fat', '<=', self.fat_to),
        ]
        if self.cc_ids:
            domain.append(('chilling_center_id', 'in', self.cc_ids.ids))

        lines = self.env['milk.collection.line'].search(domain, order="chilling_center_id, collection_date asc")

        if not lines:
            raise UserError(_("No records found for given criteria."))

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Fat Based Report')

        header_fmt = workbook.add_format({'bold': True, 'align': 'center', 'border': 1, 'bg_color': '#D9E1F2'})
        cell_fmt = workbook.add_format({'align': 'center', 'border': 1})
        num_fmt = workbook.add_format({'num_format': '#,##0.00', 'align': 'center', 'border': 1})
        total_fmt = workbook.add_format({'bold': True, 'align': 'center', 'border': 1, 'bg_color': '#FCE4D6'})

        headers = [
            "S.No.", "CC Code", "CC Name", "Producer Code", "Producer Name",
            "Category", "Procurement Date", "Supply (Shift)",
            "Fat", "Snf", "Clr", "Quantity"
        ]
        for col, header in enumerate(headers):
            sheet.write(0, col, header, header_fmt)

        row = 1
        sl_no = 1
        current_cc = None
        cc_total_qty = 0.0

        for line in lines:
            partner = line.partner_id
            cc = line.chilling_center_id

            if current_cc and cc != current_cc:
                sheet.write(row, 0, "", total_fmt)
                sheet.write(row, 1, current_cc.cc_code or '', total_fmt)
                sheet.write(row, 2, current_cc.name or '', total_fmt)
                sheet.write(row, 3, "", total_fmt)
                sheet.write(row, 4, "TOTAL", total_fmt)
                sheet.write(row, 5, "", total_fmt)
                sheet.write(row, 6, "", total_fmt)
                sheet.write(row, 7, "", total_fmt)
                sheet.write(row, 8, "", total_fmt)
                sheet.write(row, 9, "", total_fmt)
                sheet.write(row, 10, "", total_fmt)
                sheet.write(row, 11, cc_total_qty, num_fmt)
                row += 1
                cc_total_qty = 0.0

            current_cc = cc
            cc_total_qty += line.quantity

            if partner.is_farmer:
                category = "Farmer"
            elif partner.is_society_manager:
                category = "Society Manager"
            elif partner.is_model_farmer:
                category = "Model Farmer"
            else:
                category = ""

            values = [
                sl_no,
                cc.cc_code or '',
                cc.name or '',
                partner.producer_code or '',
                partner.name or '',
                category,
                line.collection_date.strftime("%d-%m-%Y") if line.collection_date else '',
                line.milk_collection_id.shift or '',
                line.fat,
                line.snf,
                line.clr,
                line.quantity,
            ]

            for col, val in enumerate(values):
                fmt = num_fmt if isinstance(val, (int, float)) and col >= 8 else cell_fmt
                sheet.write(row, col, val, fmt)

            row += 1
            sl_no += 1

        if current_cc:
            sheet.write(row, 0, "", total_fmt)
            sheet.write(row, 1, current_cc.cc_code or '', total_fmt)
            sheet.write(row, 2, current_cc.name or '', total_fmt)
            sheet.write(row, 3, "", total_fmt)
            sheet.write(row, 4, "TOTAL", total_fmt)
            sheet.write(row, 5, "", total_fmt)
            sheet.write(row, 6, "", total_fmt)
            sheet.write(row, 7, "", total_fmt)
            sheet.write(row, 8, "", total_fmt)
            sheet.write(row, 9, "", total_fmt)
            sheet.write(row, 10, "", total_fmt)
            sheet.write(row, 11, cc_total_qty, num_fmt)

        sheet.set_column(0, len(headers)-1, 18)
        workbook.close()
        output.seek(0)

        attachment = self.env['ir.attachment'].create({
            'name': f'fat_based_filtration_{self.from_date}_{self.to_date}.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(output.read()),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }
