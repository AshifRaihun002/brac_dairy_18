from odoo import models, fields, _
from odoo.exceptions import UserError
import io, base64, xlsxwriter


class LoanRecoveryReportWizard(models.TransientModel):
    _name = 'loan.recovery.report.wizard.excel'
    _description = "Farmer Loan Recovery Report Wizard"

    loan_id = fields.Many2one('loan.management', string="Loan", required=True)

    def action_export_excel(self):
        if not self.loan_id:
            raise UserError(_("Please select a Loan."))

        loan = self.loan_id

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet("Loan Recovery Report")

        merge_title = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter', 'font_size': 14})
        sub_title = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter'})
        label_format = workbook.add_format({'bold': True, 'align': 'left'})
        value_format = workbook.add_format({'align': 'left'})
        header_format = workbook.add_format({
            'bold': True, 'bg_color': '#D3D3D3', 'border': 1,
            'align': 'center', 'valign': 'vcenter'
        })
        text_format = workbook.add_format({'border': 1, 'align': 'left', 'valign': 'vcenter'})
        num_format = workbook.add_format({'border': 1, 'align': 'center', 'valign': 'vcenter'})

        sheet.set_column('A:D', 25)

        sheet.merge_range('A1:D1', 'BRAC Dairy&Food Project', merge_title)
        sheet.merge_range('A2:D2',
                          'Head Office:Brac at 66 - 66, Bir Uttam A. K Khandakar Road, Mohakhali, Dhaka-1212, Phn:+88 02-9844180-5550',
                          sub_title)
        sheet.merge_range('A3:D3', 'Farmer Loan Recovery Details Report', sub_title)

        row = 5
        sheet.write(row, 0, "CC Name :", label_format)
        sheet.write(row, 1, loan.chilling_center_id.name or '', value_format)
        sheet.write(row, 2, "CC Code :", label_format)
        sheet.write(row, 3, loan.cc_code or '', value_format)

        row += 1
        sheet.write(row, 0, "Farmer Code:", label_format)
        sheet.write(row, 1, loan.partner_id.id or '', value_format)
        sheet.write(row, 2, "Farmer Name:", label_format)
        sheet.write(row, 3, loan.partner_id.name or '', value_format)

        row += 1
        sheet.write(row, 0, "From Date:", label_format)
        sheet.write(row, 1, str(fields.Date.today()), value_format)

        row += 2
        sheet.merge_range(row, 0, row, 3, "Loan Details", sub_title)

        row += 2
        sheet.write(row, 0, "Loan Id", label_format)
        sheet.write(row, 1, str(loan.id or ''), value_format)
        row += 1
        sheet.write(row, 0, "Principal Amount", label_format)
        sheet.write(row, 1, loan.principle_amount or 0.0, value_format)
        row += 1
        sheet.write(row, 0, "Interest Amount", label_format)
        sheet.write(row, 1, loan.total_interest or 0.0, value_format)
        row += 1
        sheet.write(row, 0, "Installment Amount", label_format)
        sheet.write(row, 1, loan.installment_amount or 0.0, value_format)
        row += 1
        sheet.write(row, 0, "No Of Installments", label_format)
        sheet.write(row, 1, int(loan.loan_period or 0), value_format)

        row += 2
        sheet.merge_range(row, 0, row, 3, "Recovery Details", sub_title)

        row += 2
        sheet.write(row, 0, "Billing Last Date", header_format)
        sheet.write(row, 1, "Recovery Amount", header_format)

        installments = self.env['loan.installment'].search([
            ('loan_management_id', '=', loan.id)
        ], order='date')

        row += 1
        for inst in installments:
            sheet.write(row, 0, str(inst.date or ''), text_format)
            sheet.write(row, 1, inst.amount or 0.0, num_format)
            row += 1

        workbook.close()
        output.seek(0)
        file_data = base64.b64encode(output.read())

        attachment = self.env['ir.attachment'].create({
            'name': f'LoanRecovery_{loan.partner_id.name or "Farmer"}.xlsx',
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
