from odoo import models, fields, api
from odoo.exceptions import UserError
import io
import base64
import xlsxwriter
from datetime import datetime


class MonthlyBonusReportWizard(models.TransientModel):
    _name = "monthly.bonus.report.wizard"
    _description = "Monthly Bonus Report Wizard"

    from_date = fields.Date(required=True)
    to_date = fields.Date(required=True)
    cc_ids = fields.Many2one(
        'res.company',
        string="Chilling Centers",
        domain=[('is_chilling_center', '=', True)]
    )
    collection_point_ids = fields.Many2many(
        'stock.warehouse',
        string="Collection Points"
    )

    def action_generate_report(self):
        if self.from_date > self.to_date:
            raise UserError("From Date cannot be greater than To Date!")

        # Get head office company
        head_office = self.env['res.company'].sudo().search([
            ('is_head_office', '=', True)
        ], limit=1)

        if not head_office:
            raise UserError("No Head Office company found!")

        # Build domain for milk collection lines
        domain = [
            ('milk_collection_id.date', '>=', self.from_date),
            ('milk_collection_id.date', '<=', self.to_date),
            ('state', '=', 'complete')
        ]

        if self.cc_ids:
            domain.append(('chilling_center_id', '=', self.cc_ids.id))

        if self.collection_point_ids:
            domain.append(('warehouse_id', 'in', self.collection_point_ids.ids))

        # Fetch milk collection lines
        collection_lines = self.env['milk.collection.line'].sudo().search(domain, order='chilling_center_id, warehouse_id, partner_id')

        if not collection_lines:
            raise UserError("No data found for the selected criteria!")

        # Debug: Log the number of lines found
        # self.env['ir.logging'].sudo().create({
        #     'name': 'Monthly Bonus Report',
        #     'type': 'server',
        #     'level': 'info',
        #     'message': f'Found {len(collection_lines)} collection lines for date range {self.from_date} to {self.to_date}',
        #     'path': 'monthly.bonus.report.wizard',
        #     'line': '0',
        #     'func': 'action_generate_report'
        # })

        # Group data by CC, CP, and Producer
        grouped_data = {}
        for line in collection_lines:
            cc_code = line.partner_id.chilling_center_producer_code or ''
            cc_name = line.chilling_center_id.name or ''
            cp_name = line.warehouse_id.name or ''
            producer_code = line.producer_code or ''
            producer_name = line.partner_id.name or ''

            key = (cc_code, cc_name, cp_name, producer_code, producer_name)

            if key not in grouped_data:
                grouped_data[key] = {
                    'cc_code': cc_code,
                    'cc_name': cc_name,
                    'cp_name': cp_name,
                    'producer_code': producer_code,
                    'producer_name': producer_name,
                    'quantity': 0.0,
                    'bonus_amount': 0.0
                }

            grouped_data[key]['quantity'] += line.quantity or 0.0
            grouped_data[key]['bonus_amount'] += line.bonus_amount or 0.0

        # Sort data by CC Code, CP Name, Producer Code
        sorted_data = sorted(
            grouped_data.values(),
            key=lambda x: (x['cc_code'], x['cp_name'], x['producer_code'])
        )

        # Generate Excel report
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Monthly Bonus Report')

        # Define formats
        company_name_format = workbook.add_format({
            'bold': True,
            'font_size': 16,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1
        })

        address_format = workbook.add_format({
            'font_size': 11,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1
        })

        title_format = workbook.add_format({
            'bold': True,
            'font_size': 14,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1
        })

        date_range_format = workbook.add_format({
            'font_size': 11,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1
        })

        header_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1,
            'bg_color': '#D3D3D3',
            'text_wrap': True
        })

        cell_format = workbook.add_format({
            'align': 'left',
            'valign': 'vcenter',
            'border': 1
        })

        cell_center_format = workbook.add_format({
            'align': 'center',
            'valign': 'vcenter',
            'border': 1
        })

        number_format = workbook.add_format({
            'align': 'right',
            'valign': 'vcenter',
            'border': 1,
            'num_format': '#,##0.0'
        })

        total_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1,
            'bg_color': '#CCCCCC'
        })

        total_number_format = workbook.add_format({
            'bold': True,
            'align': 'right',
            'valign': 'vcenter',
            'border': 1,
            'bg_color': '#CCCCCC',
            'num_format': '#,##0.0'
        })

        # Set column widths
        sheet.set_column(0, 0, 12)  # CC CODE
        sheet.set_column(1, 1, 25)  # CC NAME
        sheet.set_column(2, 2, 25)  # CP NAME
        sheet.set_column(3, 3, 15)  # Producer CODE
        sheet.set_column(4, 4, 25)  # Producer NAME
        sheet.set_column(5, 5, 15)  # QUANTITY
        sheet.set_column(6, 6, 15)  # BONUS AMT

        row = 0

        # Company Name
        sheet.merge_range(row, 0, row, 6, head_office.name or '', company_name_format)
        sheet.set_row(row, 25)
        row += 1

        # Company Address
        address = head_office.street or ''
        if head_office.street2:
            address += ', ' + head_office.street2
        if head_office.city:
            address += ', ' + head_office.city
        if head_office.state_id:
            address += ', ' + head_office.state_id.name
        if head_office.zip:
            address += ' - ' + head_office.zip

        sheet.merge_range(row, 0, row, 6, address, address_format)
        sheet.set_row(row, 20)
        row += 1

        # Title
        sheet.merge_range(row, 0, row, 6, 'Monthly Bonus Report', title_format)
        sheet.set_row(row, 22)
        row += 1

        # Date Range
        date_str = f"From: {self.from_date.strftime('%d-%m-%Y')} To: {self.to_date.strftime('%d-%m-%Y')}"
        sheet.merge_range(row, 0, row, 6, date_str, date_range_format)
        sheet.set_row(row, 20)
        row += 1

        # Empty row
        row += 1

        # Column Headers
        headers = ['CC CODE', 'CC NAME', 'CP NAME', 'Producer CODE', 'Producer NAME', 'QUANTITY', 'BONUS AMT']
        for col, header in enumerate(headers):
            sheet.write(row, col, header, header_format)
        sheet.set_row(row, 25)
        row += 1

        # Data rows
        grand_total_qty = 0.0
        grand_total_bonus = 0.0

        for data in sorted_data:
            sheet.write(row, 0, data['cc_code'], cell_center_format)
            sheet.write(row, 1, data['cc_name'], cell_format)
            sheet.write(row, 2, data['cp_name'], cell_format)
            sheet.write(row, 3, data['producer_code'], cell_center_format)
            sheet.write(row, 4, data['producer_name'], cell_format)
            sheet.write(row, 5, data['quantity'], number_format)
            sheet.write(row, 6, data['bonus_amount'], number_format)

            grand_total_qty += data['quantity']
            grand_total_bonus += data['bonus_amount']

            row += 1

        # Grand Total Row
        sheet.merge_range(row, 0, row, 4, 'GRAND TOTAL', total_format)
        sheet.write(row, 5, grand_total_qty, total_number_format)
        sheet.write(row, 6, grand_total_bonus, total_number_format)
        sheet.set_row(row, 25)

        workbook.close()
        output.seek(0)
        file_data = output.read()
        output.close()

        # Create attachment
        filename = f'monthly_bonus_report_{self.from_date.strftime("%Y%m%d")}_{self.to_date.strftime("%Y%m%d")}.xlsx'
        attachment = self.env['ir.attachment'].create({
            'name': filename,
            'type': 'binary',
            'datas': base64.b64encode(file_data),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }