from odoo import models, fields, _
from odoo.exceptions import UserError
import io, base64, xlsxwriter


class LoanFarmerDueReportWizard(models.TransientModel):
    _name = 'loan.farmer.due.report.wizard'
    _description = 'Farmer Wise Monthly Due Report Wizard'

    start_date = fields.Date(string="Start Date", required=True)
    end_date = fields.Date(string="End Date", required=True)
    chilling_center_ids = fields.Many2many(
        'res.company',
        string="Chilling Centers",
        domain="[('is_chilling_center', '=', True)]"
    )

    def action_export_excel(self):
        if not self.start_date or not self.end_date:
            raise UserError(_("Please select start and end dates."))

        domain = [('state', 'in', ['approve', 'disburse'])]
        if self.chilling_center_ids:
            domain.append(('chilling_center_id', 'in', self.chilling_center_ids.ids))

        loans = self.env['loan.management'].search(domain)
        if not loans:
            raise UserError(_("No loans found for the given filters."))

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet("Farmer Monthly Due")

        title = workbook.add_format({'bold': True, 'align': 'center', 'font_size': 14})
        header = workbook.add_format({'bold': True, 'bg_color': '#D9E1F2', 'border': 1, 'align': 'center'})
        text = workbook.add_format({'border': 1, 'align': 'left'})
        number = workbook.add_format({'border': 1, 'align': 'right'})
        label = workbook.add_format({'bold': True, 'align': 'left'})
        cc_header = workbook.add_format({'bold': True, 'bg_color': '#FFD966', 'align': 'left'})
        total_row = workbook.add_format({'bold': True, 'bg_color': '#C6E0B4', 'border': 1})
        grand_total_row = workbook.add_format({'bold': True, 'bg_color': '#00B0F0', 'border': 1})

        sheet.set_column('A:J', 20)

        date_range = f"{self.start_date.strftime('%d.%m.%Y')} - {self.end_date.strftime('%d.%m.%Y')}"
        sheet.merge_range('A1:J1', 'BRAC Dairy & Food Project', title)
        sheet.merge_range('A2:J2', 'Farmer Wise Monthly Due Report', title)
        sheet.write('A4', 'DATE:', label)
        sheet.write('B4', date_range)

        row = 6
        headers = [
            'S.No',
            'Farmer Code',
            'Farmer Name',
            'Installment Amount per Milk Bill',
            'Recovery Amount to Be Collected in this Month',
            'Recovery from Milk Bills',
            'Cash Receive',
            'External Bank Adjustments',
            'Total Recovery Amount Received',
            'Due Amount',
        ]
        for col, header_text in enumerate(headers):
            sheet.write(row, col, header_text, header)
        row += 1

        grouped_data = {}
        for loan in loans:
            key = (loan.chilling_center_id.id, loan.partner_id.id)
            if key not in grouped_data:
                grouped_data[key] = {
                    'cc_name': loan.chilling_center_id.name,
                    'cc_code': loan.chilling_center_id.cc_code,
                    'farmer_code': loan.partner_id.ref,
                    'farmer_name': loan.partner_id.name,
                    'installment': loan.installment_amount or 0.0,
                    'recovery_from_milk': 0.0,
                    'cash_receive': 0.0,
                    'external_bank': 0.0,
                }

        current_cc = None
        serial = 1

        grand_installment = grand_recovery_to_be_collected = grand_recovery_from_milk = 0
        grand_cash_receive = grand_external_bank = grand_total_recovery = grand_due = 0

        for (cc_id, partner_id), vals in sorted(grouped_data.items(), key=lambda x: x[1]['cc_name']):
            if vals['cc_name'] != current_cc:
                if current_cc:
                    sheet.write(row, 2, "Total", total_row)
                    sheet.write(row, 3, cc_installment_total, total_row)
                    sheet.write(row, 4, cc_recovery_to_be_total, total_row)
                    sheet.write(row, 5, cc_recovery_milk_total, total_row)
                    sheet.write(row, 6, cc_cash_total, total_row)
                    sheet.write(row, 7, cc_bank_total, total_row)
                    sheet.write(row, 8, cc_total_recovery_total, total_row)
                    sheet.write(row, 9, cc_due_total, total_row)
                    row += 2

                cc_installment_total = cc_recovery_to_be_total = cc_recovery_milk_total = 0
                cc_cash_total = cc_bank_total = cc_total_recovery_total = cc_due_total = 0

                sheet.write(row, 0, f"CC Name: {vals['cc_name']}", cc_header)
                sheet.write(row, 2, f"CC Code: {vals['cc_code']}", cc_header)
                row += 2
                current_cc = vals['cc_name']
                serial = 1

            recovery_to_be_collected = vals['installment']
            total_recovery_received = (
                vals['recovery_from_milk'] + vals['cash_receive'] + vals['external_bank']
            )
            # due_amount = recovery_to_be_collected - total_recovery_received
            due_amount = 0.0


            sheet.write(row, 0, serial, number)
            sheet.write(row, 1, vals['farmer_code'] or '', text)
            sheet.write(row, 2, vals['farmer_name'] or '', text)
            sheet.write(row, 3, vals['installment'], number)
            sheet.write(row, 4, recovery_to_be_collected, number)
            sheet.write(row, 5, vals['recovery_from_milk'], number)
            sheet.write(row, 6, vals['cash_receive'], number)
            sheet.write(row, 7, vals['external_bank'], number)
            sheet.write(row, 8, total_recovery_received, number)
            sheet.write(row, 9, due_amount, number)

            cc_installment_total += vals['installment']
            cc_recovery_to_be_total += recovery_to_be_collected
            cc_recovery_milk_total += vals['recovery_from_milk']
            cc_cash_total += vals['cash_receive']
            cc_bank_total += vals['external_bank']
            cc_total_recovery_total += total_recovery_received
            cc_due_total += due_amount

            grand_installment += vals['installment']
            grand_recovery_to_be_collected += recovery_to_be_collected
            grand_recovery_from_milk += vals['recovery_from_milk']
            grand_cash_receive += vals['cash_receive']
            grand_external_bank += vals['external_bank']
            grand_total_recovery += total_recovery_received
            grand_due += due_amount

            serial += 1
            row += 1

        sheet.write(row, 2, "Total", total_row)
        sheet.write(row, 3, cc_installment_total, total_row)
        sheet.write(row, 4, cc_recovery_to_be_total, total_row)
        sheet.write(row, 5, cc_recovery_milk_total, total_row)
        sheet.write(row, 6, cc_cash_total, total_row)
        sheet.write(row, 7, cc_bank_total, total_row)
        sheet.write(row, 8, cc_total_recovery_total, total_row)
        sheet.write(row, 9, cc_due_total, total_row)
        row += 3

        sheet.merge_range(row, 0, row, 2, "Grand Total", grand_total_row)
        sheet.write(row, 3, grand_installment, grand_total_row)
        sheet.write(row, 4, grand_recovery_to_be_collected, grand_total_row)
        sheet.write(row, 5, grand_recovery_from_milk, grand_total_row)
        sheet.write(row, 6, grand_cash_receive, grand_total_row)
        sheet.write(row, 7, grand_external_bank, grand_total_row)
        sheet.write(row, 8, grand_total_recovery, grand_total_row)
        sheet.write(row, 9, grand_due, grand_total_row)

        workbook.close()
        output.seek(0)
        file_data = base64.b64encode(output.read())

        attachment = self.env['ir.attachment'].create({
            'name': f'Farmer_Due_Report_{self.start_date}_{self.end_date}.xlsx',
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
