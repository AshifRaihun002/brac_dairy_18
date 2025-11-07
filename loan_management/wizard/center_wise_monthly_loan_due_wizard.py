from odoo import models, fields, api, _
from odoo.exceptions import UserError
import io
import logging
import base64
from datetime import datetime

try:
    import xlsxwriter
except ImportError:
    xlsxwriter = None

_logger = logging.getLogger(__name__)


class CenterWiseMonthlyLoanDueWizard(models.TransientModel):
    _name = 'center.wise.monthly.loan.due.wizard'
    _description = 'Center Wise Monthly Loan Due Report Wizard'

    from_date = fields.Date(string="From Date", required=True, default=fields.Date.context_today)
    to_date = fields.Date(string="To Date", required=True, default=fields.Date.context_today)
    chilling_center_ids = fields.Many2many(
        'res.company',
        string="Chilling Centers",
        domain="[('is_chilling_center', '=', True)]"
    )
    excel_file = fields.Binary(string="Excel File", readonly=True)
    file_name = fields.Char(string="File Name", readonly=True)

    def action_export_excel(self):
        """Export the Center Wise Monthly Loan Due Report to Excel"""
        self.ensure_one()

        if not xlsxwriter:
            raise UserError(_("Python xlsxwriter library not found. Please install it."))

        # Get Head Office
        head_office = self.env['res.company'].sudo().search([
            ('is_head_office', '=', True)
        ], limit=1)
        if not head_office:
            raise UserError(_("No Head Office company found!"))

        # Build domain to fetch only approved and disbursed loans
        domain = [
            ('installment_start_date', '>=', self.from_date),
            ('installment_start_date', '<=', self.to_date),
            ('state', 'in', ['approve', 'disburse']),
        ]

        if self.chilling_center_ids:
            domain.append(('chilling_center_id', 'in', self.chilling_center_ids.ids))

        loans = self.env['loan.management'].sudo().search(domain, order='chilling_center_id, cc_code')
        if not loans:
            raise UserError(_("No loan records found for the selected criteria!"))

        _logger.info(f"Found {len(loans)} loans for summary report: {domain}")

        # Aggregate data by chilling center
        cc_data = {}
        for loan in loans:
            cc_id = loan.chilling_center_id.id
            if cc_id not in cc_data:
                cc_data[cc_id] = {
                    'cc_name': loan.chilling_center_id.name or '',
                    'cc_code': loan.cc_code or '',
                    'cp_name': loan.chilling_center_id.name or '',
                    'recovered_amount': 0.0,
                    'recovery_from_bill': 0.0,
                    'cash_receive': 0.0,
                }

            # Calculate amounts from loan installments within date range
            installments = self.env['loan.installment'].sudo().search([
                ('loan_management_id', '=', loan.id),
                ('date', '>=', self.from_date),
                ('date', '<=', self.to_date),
            ])

            # Sum not_adjusted amounts (Recovered Amount to be Collected)
            not_adjusted_sum = sum(
                float(inst.remaining_amount or 0.0) for inst in installments
                if inst.status == 'not_adjusted'
            )
            cc_data[cc_id]['recovered_amount'] += not_adjusted_sum

            # Sum adjusted amounts (Recovery Amount Collected from Milk Bill)
            adjusted_sum = sum(float(inst.adjusted_amount or 0.0) for inst in installments)
            cc_data[cc_id]['recovery_from_bill'] += adjusted_sum

            # Add cash recovery amount
            cc_data[cc_id]['cash_receive'] += float(loan.total_cash_recovery_amount or 0.0)

        # Create Excel file
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True, 'strings_to_numbers': False})
        worksheet = workbook.add_worksheet('Center Wise Loan Due')

        # Define formats
        title_format = workbook.add_format({
            'bold': True,
            'font_size': 14,
            'align': 'center',
            'valign': 'vcenter',
            'font_name': 'Arial',
        })

        header_format = workbook.add_format({
            'bold': True,
            'font_size': 11,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1,
            'bg_color': '#D3D3D3',
            'font_name': 'Arial',
        })

        date_format = workbook.add_format({
            'font_size': 11,
            'align': 'center',
            'valign': 'vcenter',
            'font_name': 'Arial',
        })

        cell_format = workbook.add_format({
            'font_size': 10,
            'align': 'left',
            'valign': 'vcenter',
            'border': 1,
            'font_name': 'Arial',
        })

        number_format = workbook.add_format({
            'font_size': 10,
            'align': 'right',
            'valign': 'vcenter',
            'border': 1,
            'num_format': '#,##0.00',
            'font_name': 'Arial',
        })

        total_format = workbook.add_format({
            'bold': True,
            'font_size': 10,
            'align': 'left',
            'valign': 'vcenter',
            'border': 1,
            'bg_color': '#E8E8E8',
            'font_name': 'Arial',
        })

        total_number_format = workbook.add_format({
            'bold': True,
            'font_size': 10,
            'align': 'right',
            'valign': 'vcenter',
            'border': 1,
            'num_format': '#,##0.00',
            'bg_color': '#E8E8E8',
            'font_name': 'Arial',
        })

        # Set column widths
        worksheet.set_column('A:A', 15)
        worksheet.set_column('B:B', 12)
        worksheet.set_column('C:C', 20)
        worksheet.set_column('D:D', 25)
        worksheet.set_column('E:E', 25)
        worksheet.set_column('F:F', 15)
        worksheet.set_column('G:G', 25)
        worksheet.set_column('H:H', 15)

        row = 0

        # Company Name
        worksheet.merge_range(row, 0, row, 7, head_office.name or '', title_format)
        row += 1

        # Company Address
        company_address = ', '.join(filter(None, [
            head_office.street,
            head_office.city,
            head_office.state_id.name if head_office.state_id else None,
            head_office.zip
        ]))
        worksheet.merge_range(row, 0, row, 7, company_address or '', date_format)
        row += 1

        # Report Title
        worksheet.merge_range(row, 0, row, 7, 'Center Wise Monthly Loan Due Report', title_format)
        row += 1

        # Date Range
        date_range = f"From {self.from_date.strftime('%d/%m/%Y')} To {self.to_date.strftime('%d/%m/%Y')}"
        worksheet.merge_range(row, 0, row, 7, date_range, date_format)
        row += 1

        # Headers
        headers = [
            'CC Name',
            'CC Code',
            'CP Name',
            'Recovered Amount to be Collected in this Month',
            'Recovery Amount Collected from Milk Bill',
            'Cash Receive',
            'Total Recovery Amount Received',
            'Due Amount'
        ]

        for col, header in enumerate(headers):
            worksheet.write(row, col, header, header_format)
        row += 1

        # Initialize totals
        total_recovered = 0.0
        total_recovery_from_bill = 0.0
        total_cash_receive = 0.0
        total_recovery_received = 0.0
        total_due_amount = 0.0

        # Write data rows
        for cc_id, data in sorted(cc_data.items(), key=lambda x: x[1]['cc_code']):
            # Calculate Total Recovery Amount Received
            total_recovery = data['recovery_from_bill'] + data['cash_receive']
            due_amount = data['recovered_amount']

            worksheet.write(row, 0, data['cc_name'], cell_format)
            worksheet.write(row, 1, data['cc_code'], cell_format)
            worksheet.write(row, 2, data['cp_name'], cell_format)
            worksheet.write(row, 3, data['recovered_amount'], number_format)
            worksheet.write(row, 4, data['recovery_from_bill'], number_format)
            worksheet.write(row, 5, data['cash_receive'], number_format)
            worksheet.write(row, 6, total_recovery, number_format)
            worksheet.write(row, 7, due_amount, number_format)

            # Add to totals
            total_recovered += data['recovered_amount']
            total_recovery_from_bill += data['recovery_from_bill']
            total_cash_receive += data['cash_receive']
            total_recovery_received += total_recovery
            total_due_amount += due_amount

            row += 1

        # Write totals row
        worksheet.write(row, 0, 'TOTALS', total_format)
        worksheet.write(row, 1, '', total_format)
        worksheet.write(row, 2, '', total_format)
        worksheet.write(row, 3, total_recovered, total_number_format)
        worksheet.write(row, 4, total_recovery_from_bill, total_number_format)
        worksheet.write(row, 5, total_cash_receive, total_number_format)
        worksheet.write(row, 6, total_recovery_received, total_number_format)
        worksheet.write(row, 7, total_due_amount, total_number_format)

        # Close workbook properly
        workbook.close()

        # Get the Excel data
        excel_data = output.getvalue()
        output.close()

        # CRITICAL: Base64 encode the binary data for Odoo
        excel_data_base64 = base64.b64encode(excel_data)

        # Generate file name
        file_name = f"Center_Wise_Monthly_Loan_Due_{self.from_date.strftime('%d%m%Y')}_to_{self.to_date.strftime('%d%m%Y')}.xlsx"

        # Save the file with base64 encoded data
        self.write({
            'excel_file': excel_data_base64,
            'file_name': file_name,
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content?model={self._name}&id={self.id}&field=excel_file&download=true&filename={file_name}',
            'target': 'new',
        }