from odoo import models, fields, api
from odoo.exceptions import UserError
from datetime import datetime, timedelta
import io
import xlsxwriter
import base64


class DayWiseQuantityReportWizard(models.TransientModel):
    _name = "day.wise.quantity.report.wizard"
    _description = "Day Wise Quantity Report Wizard"

    from_date = fields.Date(string="From Date", required=True)
    to_date = fields.Date(string="To Date", required=True)
    region_ids = fields.Many2many('region.region', string="Region", required=True)
    area_ids = fields.Many2many('area.area', string="Area")
    cc_ids = fields.Many2many(
        'res.company',
        string="Chilling Centers",
        domain=[('is_chilling_center', '=', True)]
    )
    excel_file = fields.Binary(string="Excel File", readonly=True)
    file_name = fields.Char(string="File Name", readonly=True)

    def action_generate_report(self):
        """Generate the Day Wise Quantity Report in Excel format."""
        if self.from_date > self.to_date:
            raise UserError("From Date cannot be greater than To Date!")

        # Get head office company
        head_office = self.env['res.company'].sudo().search([
            ('is_head_office', '=', True)
        ], limit=1)

        if not head_office:
            raise UserError("No Head Office company found!")

        # Generate Excel file
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet('Day Wise Quantity Report')

        # Define formats
        company_name_format = workbook.add_format({
            'bold': True,
            'font_size': 18,
            'align': 'center',
            'valign': 'vcenter',
            'fg_color': '#D9E1F2',
            'border': 1
        })

        company_address_format = workbook.add_format({
            'font_size': 10,
            'align': 'center',
            'valign': 'vcenter',
            'fg_color': '#E7E6E6',
            'border': 1
        })

        title_format = workbook.add_format({
            'bold': True,
            'font_size': 16,
            'align': 'center',
            'valign': 'vcenter',
            'fg_color': '#D9E1F2',
            'border': 1
        })

        date_range_format = workbook.add_format({
            'bold': True,
            'font_size': 11,
            'align': 'center',
            'valign': 'vcenter',
            'fg_color': '#E7E6E6',
            'border': 1
        })

        header_format = workbook.add_format({
            'bold': True,
            'bg_color': '#4F81BD',
            'font_color': 'white',
            'border': 1,
            'align': 'center',
            'valign': 'vcenter',
            'text_wrap': True
        })

        cell_format = workbook.add_format({
            'border': 1,
            'align': 'left',
            'valign': 'vcenter'
        })

        number_format = workbook.add_format({
            'border': 1,
            'align': 'right',
            'valign': 'vcenter',
            'num_format': '#,##0.00'
        })

        # Generate date columns based on date range
        date_columns = []
        current_date = self.from_date

        while current_date <= self.to_date:
            date_str = current_date.strftime('%Y/%m/%d')
            date_columns.append({
                'date': current_date,
                'date_str': date_str
            })
            current_date += timedelta(days=1)

        # Calculate total columns (added 1 for Legacy ID column)
        total_columns = 5 + len(date_columns) + 3  # 5 fixed + date columns + 3 summary columns

        row_index = 0

        # Write Company Name (Row 0)
        worksheet.merge_range(row_index, 0, row_index, total_columns - 1,
                            head_office.name or '', company_name_format)
        worksheet.set_row(row_index, 30)
        row_index += 1

        # Write Company Address (Row 1)
        company_address = head_office.street or ''
        if head_office.city:
            company_address += ', ' + head_office.city
        if head_office.state_id:
            company_address += ', ' + head_office.state_id.name
        if head_office.zip:
            company_address += ' - ' + head_office.zip
        worksheet.merge_range(row_index, 0, row_index, total_columns - 1,
                            company_address, company_address_format)
        worksheet.set_row(row_index, 20)
        row_index += 1

        # Write Title (Row 2)
        worksheet.merge_range(row_index, 0, row_index, total_columns - 1,
                            'Day-wise Quantity Report', title_format)
        worksheet.set_row(row_index, 25)
        row_index += 1

        # Write Date Range (Row 3)
        date_range_text = f"Date Range: {self.from_date.strftime('%d/%m/%Y')} to {self.to_date.strftime('%d/%m/%Y')}"
        worksheet.merge_range(row_index, 0, row_index, total_columns - 1,
                            date_range_text, date_range_format)
        worksheet.set_row(row_index, 20)
        row_index += 1

        # Set column widths
        worksheet.set_column('A:A', 8)  # Code
        worksheet.set_column('B:B', 12)  # Legacy ID
        worksheet.set_column('C:C', 20)  # Name
        worksheet.set_column('D:D', 12)  # categoryType
        worksheet.set_column('E:E', 18)  # C.P Name

        # Set width for date columns
        col_index = 5
        for _ in date_columns:
            worksheet.set_column(col_index, col_index, 12)
            col_index += 1

        # Set width for summary columns
        worksheet.set_column(col_index, col_index, 12)  # Total Qty
        worksheet.set_column(col_index + 1, col_index + 1, 15)  # Total Amount
        worksheet.set_column(col_index + 2, col_index + 2, 15)  # Avg Qty Per Day

        # Write headers (Row 4)
        headers = ['Code', 'Legacy ID', 'Name', 'categoryType', 'C.P Name']

        # Add date headers dynamically
        for date_col in date_columns:
            headers.append(date_col['date_str'])

        headers.extend(['Total Qty', 'Total Amount', 'Avg Qty Per Day'])

        header_row = row_index
        for col_num, header in enumerate(headers):
            worksheet.write(header_row, col_num, header, header_format)

        # Set row height for header
        worksheet.set_row(header_row, 30)
        row_index += 1

        # Get filtered data
        data_records = self._get_report_data()

        # Write data rows
        row_num = row_index  # Start after all header rows

        for record in data_records:
            worksheet.write(row_num, 0, record['code'] or '', cell_format)
            worksheet.write(row_num, 1, record['legacy_id'] or '', cell_format)
            worksheet.write(row_num, 2, record['name'] or '', cell_format)
            worksheet.write(row_num, 3, record['category_type'] or '', cell_format)
            worksheet.write(row_num, 4, record['cp_name'] or '', cell_format)

            # Write quantities for each date
            col = 5
            total_qty = 0
            total_amount = 0

            for date_col in date_columns:
                date_key = date_col['date'].strftime('%Y-%m-%d')
                qty = record['date_quantities'].get(date_key, 0.0)
                amount = record['date_amounts'].get(date_key, 0.0)

                worksheet.write(row_num, col, qty, number_format)
                total_qty += qty
                total_amount += amount
                col += 1

            days_with_collection = sum(1 for date_col in date_columns
                                       if record['date_quantities'].get(date_col['date'].strftime('%Y-%m-%d'), 0.0) > 0)
            avg_qty = total_qty / days_with_collection if days_with_collection > 0 else 0
            worksheet.write(row_num, col, total_qty, number_format)
            worksheet.write(row_num, col + 1, total_amount, number_format)
            worksheet.write(row_num, col + 2, avg_qty, number_format)

            row_num += 1

        workbook.close()
        output.seek(0)

        # Save the file
        file_data = base64.b64encode(output.read())
        self.write({
            'excel_file': file_data,
            'file_name': f'day_wise_quantity_report_{self.from_date}_to_{self.to_date}.xlsx'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content?model={self._name}&id={self.id}&field=excel_file&download=true&filename={self.file_name}',
            'target': 'self',
        }

    def _get_report_data(self):
        """
        Fetch partner-wise, day-wise milk quantity and amount data.
        Returns a list of dicts for report generation.
        """
        partner_domain = [
            ('active', '=', True),
            '|', '|',
            ('is_farmer', '=', True),
            ('is_society_manager', '=', True),
            ('is_model_farmer', '=', True)
        ]

        collection_domain = [
            ('collection_date', '>=', self.from_date),
            ('collection_date', '<=', self.to_date),
            ('state', '=', 'complete')
        ]

        if self.region_ids:
            collection_domain.append(('milk_collection_id.region_id', 'in', self.region_ids.ids))
        if self.area_ids:
            collection_domain.append(('milk_collection_id.area_id', 'in', self.area_ids.ids))
        if self.cc_ids:
            collection_domain.append(('chilling_center_id', 'in', self.cc_ids.ids))

        # Fetch all lines
        collection_lines = self.env['milk.collection.line'].sudo().search(collection_domain)

        # Build a nested dictionary: {partner_id: {date: {'qty': X, 'amount': Y}}}
        daily_data = {}

        for line in collection_lines:
            pid = line.partner_id.id
            date_key = line.collection_date.strftime('%Y-%m-%d')

            if pid not in daily_data:
                daily_data[pid] = {}

            if date_key not in daily_data[pid]:
                daily_data[pid][date_key] = {'qty': 0.0, 'amount': 0.0}

            daily_data[pid][date_key]['qty'] += line.quantity or 0.0
            daily_data[pid][date_key]['amount'] += line.amount or 0.0

        # Build report-ready structure
        report_data = []

        partners = self.env['res.partner'].sudo().search(partner_domain)

        for partner in partners:
            if partner.id not in daily_data:
                continue

            partner_lines = daily_data[partner.id]

            # Determine partner category
            if partner.is_farmer:
                category_type = 'FARMER'
            elif partner.is_society_manager:
                category_type = 'SOCIETY'
            elif partner.is_model_farmer:
                category_type = 'MODEL FARMER'
            else:
                category_type = ''

            # Determine Collection Point (latest collection warehouse)
            partner_line_ids = collection_lines.filtered(lambda l: l.partner_id.id == partner.id)
            cp_name = ''
            if partner_line_ids:
                latest_line = partner_line_ids.sorted(key=lambda l: l.collection_date, reverse=True)[0]
                if latest_line.milk_collection_id and latest_line.milk_collection_id.warehouse_id:
                    cp_name = latest_line.milk_collection_id.warehouse_id.name

            # Prepare per-day quantities and amounts
            date_quantities = {}
            date_amounts = {}

            for date_key, values in partner_lines.items():
                date_quantities[date_key] = values['qty']
                date_amounts[date_key] = values['amount']

            report_data.append({
                'code': partner.producer_code or '',
                'legacy_id': partner.chilling_center_producer_code or '',
                'name': partner.name,
                'category_type': category_type,
                'cp_name': cp_name,
                'date_quantities': date_quantities,
                'date_amounts': date_amounts
            })

        report_data.sort(key=lambda x: x['name'])
        return report_data