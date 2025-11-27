from odoo import models, fields
from odoo.exceptions import UserError
import io
import base64
import xlsxwriter


class BonusPaymentBankAdviceWizard(models.TransientModel):
    _name = "bonus.payment.bank.advice.wizard"
    _description = "Bonus Payment Bank Advice Wizard"

    payment_id = fields.Many2one('bonus.payment', string="Bonus Payment", required=True)

    select_type = fields.Selection([
        ('bbl', 'BRAC Bank'),
        ('other', 'Other Bank'),
        ('bkash', 'bKash'),
    ], string="Select Advice Type", required=True)

    def action_generate_report(self):
        self.ensure_one()

        if not self.payment_id:
            raise UserError("No payment found!")

        if self.select_type == 'bbl':
            return self._generate_bbl_report()

        if self.select_type == 'other':
            return self._generate_other_bank_report()

        if self.select_type == 'bkash':
            return self._generate_bkash_report()

    def _generate_bbl_report(self):
        payment = self.payment_id
        lines = payment.payment_line_ids.filtered(
            lambda l: l.active_payment_method == 'bank'
                      and l.bank_id
                      and l.bank_id.is_bracbank
        )

        headers = [
            "Beneficiary Bank Account No", "Farmer Name", "Receiver Name", "Amount",
            "Routing Number", "Bank Code", "Narration", "E-mail 01", "E-mail 02",
            "CC Name", "Payment Execution Date"
        ]

        return self._generate_excel_file(
            payment, lines, headers,
            filename="brac_bank_advice.xlsx"
        )

    def _generate_other_bank_report(self):
        payment = self.payment_id
        lines = payment.payment_line_ids.filtered(
            lambda l: l.active_payment_method == 'bank'
                      and l.bank_id
                      and not l.bank_id.is_bracbank
        )

        headers = [
            "Beneficiary Bank Account No", "Farmer Name", "Receiver Name", "Amount",
            "Routing Number", "Bank Code", "Narration", "E-mail 01", "E-mail 02",
            "CC Name", "Payment Execution Date"
        ]

        return self._generate_excel_file(
            payment, lines, headers,
            filename="other_bank_advice.xlsx"
        )


    def _generate_bkash_report(self):
        payment = self.payment_id
        lines = payment.payment_line_ids.filtered(lambda l: l.active_payment_method == 'bkash')

        headers = [
            "Farmer Bkash No", "Farmer Code", "Farmer Name", "Amount",
            "Narration", "Mobile Number", "E-mail 01", "CC Name", "CC Code"
        ]

        return self._generate_excel_file(
            payment, lines, headers,
            filename="bkash_advice.xlsx"
        )

    def _generate_excel_file(self, payment, lines, headers, filename):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet("Payment Advice")

        # ===== Formats =====
        group_header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'font_size': 12, 'border': 1, 'bg_color': '#D9E1F2'
        })

        title_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'font_size': 14, 'bg_color': '#D9E1F2', 'border': 1
        })

        header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1, 'bg_color': '#4F81BD', 'font_color': 'white'
        })

        cell_format = workbook.add_format({
            'align': 'center', 'valign': 'vcenter', 'border': 1
        })

        # ===== Head Office =====
        head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)
        if not head_office:
            raise UserError("No Head Office company found!")

        sheet.merge_range("A1:I1", head_office.name or "", group_header_format)
        address_parts = [
            head_office.street or "",
            head_office.street2 or "",
            head_office.city or "",
            head_office.state_id.name or ""
        ]
        address = ", ".join([p for p in address_parts if p])
        sheet.merge_range("A2:I2", address or "", group_header_format)

        sheet.merge_range('A3:I3', "Bank Advice Report", title_format)

        for col, h in enumerate(headers):
            sheet.write(3, col, h, header_format)

        row = 4  # Data starts from row 5

        for line in lines:

            routing_number = line.branch_id.routing_number if line.branch_id else ""


            move_type = payment.payment_move_ids[:1].farmer_payment_type

            if move_type == 'bill':
                narration = "Farmers Milk Bills"
            elif move_type == 'bonus':
                narration = "Farmers Milk Bonus"
            else:
                narration = payment.name or ""

            if self.select_type == 'bkash':
                # BKASH DATA ROW
                data = [
                    line.bkash_account_number or "",
                    line.partner_id.producer_code or "",
                    line.partner_id.name or "",
                    line.amount or 0.0,
                    narration,  # updated
                    line.partner_id.mobile_number or "",
                    "",  # Email 01
                    line.company_id.name or "",
                    line.company_id.cc_code or "",
                ]
            else:
                # BANK DATA ROW
                data = [
                    line.account_number or "",
                    line.partner_id.name or "",
                    line.partner_id.name or "",
                    line.amount or 0.0,
                    routing_number,
                    "",  # Bank Code
                    narration,
                    "",  # Email 01
                    "",  # Email 02
                    line.company_id.name or "",
                    str(payment.payment_date) if payment.payment_date else "",
                ]

            # Write row
            for col, value in enumerate(data):
                sheet.write(row, col, value, cell_format)

            row += 1

        sheet.set_column(0, len(headers) - 1, 20)

        workbook.close()
        output.seek(0)
        file_data = output.read()

        attachment = self.env['ir.attachment'].create({
            'name': filename,
            'type': 'binary',
            'datas': base64.b64encode(file_data),
            'res_model': 'bonus.payment.bank.advice.wizard',
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }
