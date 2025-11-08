from odoo import models, fields, api, _
from odoo.exceptions import UserError
import base64
from io import BytesIO
import xlsxwriter
import logging

_logger = logging.getLogger(__name__)

class CCWiseLoanSummaryWizard(models.TransientModel):
    _name = 'cc.wise.loan.summary.wizard'
    _description = 'CC Wise Loan Summary Report Wizard'

    from_date = fields.Date(string="From Date", required=True, default=fields.Date.context_today)
    to_date = fields.Date(string="To Date", required=True, default=fields.Date.context_today)
    loan_type = fields.Selection([
        ('internal', 'Internal'),
        ('external', 'External'),
    ], string="Loan Type")
    chilling_center_ids = fields.Many2many(
        'res.company',
        string="Chilling Centers",
        domain="[('is_chilling_center', '=', True)]"
    )
    excel_file = fields.Binary(string="Excel File", readonly=True)
    file_name = fields.Char(string="File Name", readonly=True)

    @api.constrains('from_date', 'to_date')
    def _check_dates(self):
        for rec in self:
            if rec.from_date and rec.to_date and rec.from_date > rec.to_date:
                raise UserError(_("From Date cannot be greater than To Date!"))

    def action_export_excel(self):
        self.ensure_one()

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
        if self.loan_type:
            domain.append(('loan_type', '=', self.loan_type))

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
                    'cc_name': loan.chilling_center_id.name,
                    'cc_code': loan.cc_code or '',
                    'principle_amount': 0.0,
                    'total_interest': 0.0,
                    'total_adjusted_amount': 0.0,
                    'remaining_amount': 0.0,
                }

            cc_data[cc_id]['principle_amount'] += loan.principle_amount or 0.0
            cc_data[cc_id]['total_interest'] += loan.total_interest or 0.0
            cc_data[cc_id]['total_adjusted_amount'] += loan.total_adjusted_amount or 0.0
            cc_data[cc_id]['remaining_amount'] += loan.remaining_amount or 0.0

        # Excel generation
        output = BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet('CC Wise Loan Summary')

        # Formatting
        header_format = workbook.add_format({'bold': True, 'font_size': 14, 'align': 'center', 'valign': 'vcenter'})
        title_format = workbook.add_format({'bold': True, 'font_size': 16, 'align': 'center', 'valign': 'vcenter'})
        date_format = workbook.add_format({'font_size': 11, 'align': 'center', 'valign': 'vcenter'})
        loan_type_format = workbook.add_format({'bold': True, 'font_size': 12, 'align': 'center', 'valign': 'vcenter', 'bg_color': '#E8F4F8'})
        column_header_format = workbook.add_format({
            'bold': True, 'font_size': 11, 'align': 'center', 'valign': 'vcenter', 'border': 1, 'bg_color': '#D3D3D3'
        })
        cell_format = workbook.add_format({'font_size': 10, 'align': 'left', 'valign': 'vcenter', 'border': 1})
        number_format = workbook.add_format({'font_size': 10, 'align': 'right', 'valign': 'vcenter', 'border': 1, 'num_format': '#,##0.00'})
        total_format = workbook.add_format({
            'bold': True, 'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'border': 1, 'bg_color': '#FFFF00'
        })
        total_number_format = workbook.add_format({
            'bold': True, 'font_size': 11, 'align': 'right', 'valign': 'vcenter', 'border': 1,
            'bg_color': '#FFFF00', 'num_format': '#,##0.00'
        })

        # Set columns
        worksheet.set_column('A:A', 5)
        worksheet.set_column('B:B', 25)
        worksheet.set_column('C:C', 12)
        worksheet.set_column('D:G', 18)

        row = 0

        # Header info
        worksheet.merge_range(row, 0, row, 6, head_office.name, header_format)
        row += 1

        company_address = ', '.join(filter(None, [
            head_office.street, head_office.city,
            head_office.state_id.name if head_office.state_id else None, head_office.zip
        ]))
        worksheet.merge_range(row, 0, row, 6, company_address, date_format)
        row += 1

        worksheet.merge_range(row, 0, row, 6, 'CC Wise Loan Summary Report', title_format)
        row += 1

        date_range = f"From {self.from_date.strftime('%d-%m-%Y')} To {self.to_date.strftime('%d-%m-%Y')}"
        worksheet.merge_range(row, 0, row, 6, date_range, date_format)
        row += 1

        # Add Loan Type heading if selected
        if self.loan_type:
            loan_type_text = 'Internal' if self.loan_type == 'internal' else 'External'
            worksheet.merge_range(row, 0, row, 6, loan_type_text, loan_type_format)
            row += 1

        row += 1  # Extra spacing before headers

        # Headers
        headers = ['SL', 'CC Name', 'CC Code', 'Principal Amount', 'Interest Amount', 'Recovery Amount', 'Remaining Amount']
        for col, header in enumerate(headers):
            worksheet.write(row, col, header, column_header_format)
        row += 1

        # Write data
        sl_no = 1
        total_principle = total_interest = total_recovery = total_remaining = 0

        for cc_id in sorted(cc_data.keys()):
            cc_info = cc_data[cc_id]
            worksheet.write(row, 0, sl_no, cell_format)
            worksheet.write(row, 1, cc_info['cc_name'], cell_format)
            worksheet.write(row, 2, cc_info['cc_code'], cell_format)
            worksheet.write(row, 3, cc_info['principle_amount'], number_format)
            worksheet.write(row, 4, cc_info['total_interest'], number_format)
            worksheet.write(row, 5, cc_info['total_adjusted_amount'], number_format)
            worksheet.write(row, 6, cc_info['remaining_amount'], number_format)

            total_principle += cc_info['principle_amount']
            total_interest += cc_info['total_interest']
            total_recovery += cc_info['total_adjusted_amount']
            total_remaining += cc_info['remaining_amount']

            sl_no += 1
            row += 1

        # Grand total
        worksheet.merge_range(row, 0, row, 2, 'Grand Total', total_format)
        worksheet.write(row, 3, total_principle, total_number_format)
        worksheet.write(row, 4, total_interest, total_number_format)
        worksheet.write(row, 5, total_recovery, total_number_format)
        worksheet.write(row, 6, total_remaining, total_number_format)

        workbook.close()
        output.seek(0)

        file_name = f"CC_Wise_Loan_Summary_{self.from_date}_{self.to_date}.xlsx"
        self.write({
            'excel_file': base64.b64encode(output.read()),
            'file_name': file_name,
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content?model={self._name}&id={self.id}&field=excel_file&download=true&filename={file_name}',
            'target': 'self',
        }