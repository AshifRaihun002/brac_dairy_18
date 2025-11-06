from odoo import models, fields, _
from odoo.exceptions import UserError
import io, base64, xlsxwriter


class LoanFarmerSummaryWizard(models.TransientModel):
    _name = 'loan.farmer.summary.wizard'
    _description = 'Farmer-wise Loan Summary Report Wizard'

    date = fields.Date(string="As on Date", required=True, default=fields.Date.context_today)
    chilling_center_ids = fields.Many2many(
        'res.company',
        string="Chilling Centers",
        domain="[('is_chilling_center', '=', True)]",
    )

    def action_export_excel(self):
        if not self.date:
            raise UserError(_("Please select a date."))

        # 🔹 Only include disbursed loans
        domain = [('state', '=', 'disburse')]
        if self.chilling_center_ids:
            domain.append(('chilling_center_id', 'in', self.chilling_center_ids.ids))

        loans = self.env['loan.management'].search(domain)
        if not loans:
            raise UserError(_("No disbursed loans found for the given filters."))

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet("Farmer Loan Summary")

        title = workbook.add_format({'bold': True, 'align': 'center', 'font_size': 14})
        header = workbook.add_format({'bold': True, 'bg_color': '#D9E1F2', 'border': 1, 'align': 'center'})
        text = workbook.add_format({'border': 1, 'align': 'left'})
        number = workbook.add_format({'border': 1, 'align': 'right'})
        label = workbook.add_format({'bold': True, 'align': 'left'})
        cc_header = workbook.add_format({'bold': True, 'bg_color': '#BDD7EE', 'border': 1, 'align': 'left'})
        total_row = workbook.add_format({'bold': True, 'bg_color': '#FCE4D6', 'border': 1, 'align': 'right'})
        grand_total_row = workbook.add_format({'bold': True, 'bg_color': '#C6EFCE', 'border': 1, 'align': 'right'})

        sheet.set_column('A:G', 20)

        sheet.merge_range('A1:G1', 'BRAC Dairy & Food Project', title)
        sheet.merge_range('A2:G2', 'Farmer-wise Loan Summary Report', title)
        sheet.write('A4', 'As on Date:', label)
        sheet.write('B4', str(self.date))

        if self.chilling_center_ids:
            cc_names = ', '.join(self.chilling_center_ids.mapped('name'))
            sheet.write('C4', 'Chilling Centers:', label)
            sheet.write('D4', cc_names)

        row = 6
        headers = ['S.No', 'Farmer Code', 'Farmer Name', 'Principal Amount', 'Interest Amount', 'Recovery Amount',
                   'Remaining Amount']
        for col, header_text in enumerate(headers):
            sheet.write(row, col, header_text, header)
        row += 1

        grouped_data = {}
        for loan in loans:
            if loan.state != 'disburse':
                continue

            key = (loan.chilling_center_id.id, loan.partner_id.id)
            if key not in grouped_data:
                grouped_data[key] = {
                    'cc_name': loan.chilling_center_id.name,
                    'cc_code': loan.chilling_center_id.cc_code,
                    'farmer_code': loan.partner_id.ref,
                    'farmer_name': loan.partner_id.name,
                    'principal': 0.0,
                    'interest': 0.0,
                    'recovery': 0.0,
                }

            grouped_data[key]['principal'] += loan.principle_amount or 0.0
            grouped_data[key]['interest'] += loan.total_interest or 0.0
            recovery = sum(loan.loan_installment_line_ids.filtered(lambda l: l.date <= self.date).mapped('amount'))
            grouped_data[key]['recovery'] += recovery

        current_cc = None
        serial = 1

        g_principal = g_interest = g_recovery = g_remaining = 0.0
        cc_principal = cc_interest = cc_recovery = cc_remaining = 0.0

        for (cc_id, partner_id), vals in sorted(grouped_data.items(), key=lambda x: x[1]['cc_name']):
            if vals['cc_name'] != current_cc:
                if current_cc:
                    sheet.write(row, 2, "Total", total_row)
                    sheet.write(row, 3, cc_principal, total_row)
                    sheet.write(row, 4, cc_interest, total_row)
                    sheet.write(row, 5, cc_recovery, total_row)
                    sheet.write(row, 6, cc_remaining, total_row)
                    row += 2
                    cc_principal = cc_interest = cc_recovery = cc_remaining = 0.0

                sheet.merge_range(row, 0, row, 6, f"CC Name: {vals['cc_name']}    |    CC Code: {vals['cc_code']}",
                                  cc_header)
                row += 1
                serial = 1
                current_cc = vals['cc_name']

            remaining = (vals['principal'] + vals['interest']) - vals['recovery']

            sheet.write(row, 0, serial, number)
            sheet.write(row, 1, vals['farmer_code'] or '', text)
            sheet.write(row, 2, vals['farmer_name'] or '', text)
            sheet.write(row, 3, vals['principal'], number)
            sheet.write(row, 4, vals['interest'], number)
            sheet.write(row, 5, vals['recovery'], number)
            sheet.write(row, 6, remaining, number)

            cc_principal += vals['principal']
            cc_interest += vals['interest']
            cc_recovery += vals['recovery']
            cc_remaining += remaining

            g_principal += vals['principal']
            g_interest += vals['interest']
            g_recovery += vals['recovery']
            g_remaining += remaining

            row += 1
            serial += 1

        if current_cc:
            sheet.write(row, 2, "Total", total_row)
            sheet.write(row, 3, cc_principal, total_row)
            sheet.write(row, 4, cc_interest, total_row)
            sheet.write(row, 5, cc_recovery, total_row)
            sheet.write(row, 6, cc_remaining, total_row)
            row += 2

        sheet.merge_range(row, 0, row, 2, "GRAND TOTAL", grand_total_row)
        sheet.write(row, 3, g_principal, grand_total_row)
        sheet.write(row, 4, g_interest, grand_total_row)
        sheet.write(row, 5, g_recovery, grand_total_row)
        sheet.write(row, 6, g_remaining, grand_total_row)

        workbook.close()
        output.seek(0)
        file_data = base64.b64encode(output.read())

        attachment = self.env['ir.attachment'].create({
            'name': f'Farmer_Loan_Summary_{self.date}.xlsx',
            'type': 'binary',
            'datas': file_data,
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }
