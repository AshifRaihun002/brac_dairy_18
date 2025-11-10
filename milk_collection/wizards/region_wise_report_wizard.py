from odoo import models, fields, api
from odoo.exceptions import UserError
import calendar
from datetime import datetime, timedelta
import io
import base64
import xlsxwriter


class RegionWiseReportWizard(models.TransientModel):
    _name = "region.wise.report.wizard"
    _description = "Region Wise Report Wizard"

    @api.model
    def _get_year_selection(self):
        """Generate year selection from 2000 to current year"""
        current_year = fields.Date.today().year
        years = [(str(year), str(year)) for year in range(2000, current_year + 1)]
        return years

    year = fields.Selection(
        selection=_get_year_selection,
        string="Year",
        required=True,
        default=lambda self: str(fields.Date.today().year)
    )

    month = fields.Selection(
        [(str(m), calendar.month_name[m]) for m in range(1, 13)],
        string="Month",
        required=True,
        default=lambda self: str(fields.Date.today().month)
    )

    region_ids = fields.Many2many(
        'region.region',
        string="Regions",
        required=True,
        help="Select one or more regions for the report"
    )

    def action_generate_report(self):
        """Generate Region Wise Excel Report"""
        self.ensure_one()

        # Get head office company
        head_office = self.env['res.company'].sudo().search([
            ('is_head_office', '=', True)
        ], limit=1)

        if not head_office:
            raise UserError("No Head Office company found!")

        # Calculate date range
        month_int = int(self.month)
        year = int(self.year)  # Convert to int since year is now string from selection
        first_day = datetime(year, month_int, 1).date()
        last_day = datetime(year, month_int, calendar.monthrange(year, month_int)[1]).date()

        # Prepare company address
        company_address = head_office.street or ''
        if head_office.city:
            company_address += ', ' + head_office.city
        if head_office.state_id:
            company_address += ', ' + head_office.state_id.name
        if head_office.zip:
            company_address += ' - ' + head_office.zip

        # Get data for selected regions using ORM
        report_data = self._get_report_data(first_day, last_day)

        # Generate Excel
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Region Wise Report')

        # Define formats
        title_format = workbook.add_format({
            'bold': True,
            'font_size': 14,
            'align': 'center',  # Changed to center
            'valign': 'vcenter'
        })

        address_format = workbook.add_format({
            'font_size': 10,
            'align': 'center',  # Changed to center
            'valign': 'vcenter'
        })

        report_title_format = workbook.add_format({
            'bold': True,
            'font_size': 12,
            'align': 'left',
            'valign': 'vcenter'
        })

        date_range_format = workbook.add_format({
            'font_size': 11,
            'align': 'right',
            'valign': 'vcenter',
            'bold': True
        })

        header_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1,
            'bg_color': '#D3D3D3'
        })

        date_cell_format = workbook.add_format({
            'align': 'center',
            'valign': 'vcenter',
            'border': 1
        })

        number_format = workbook.add_format({
            'align': 'right',
            'valign': 'vcenter',
            'border': 1,
            'num_format': '#,##0'
        })

        total_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1,
            'bg_color': '#D3D3D3'
        })

        total_number_format = workbook.add_format({
            'bold': True,
            'align': 'right',
            'valign': 'vcenter',
            'border': 1,
            'bg_color': '#D3D3D3',
            'num_format': '#,##0'
        })

        avg_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1,
            'bg_color': '#E8E8E8'
        })

        avg_number_format = workbook.add_format({
            'bold': True,
            'align': 'right',
            'valign': 'vcenter',
            'border': 1,
            'bg_color': '#E8E8E8',
            'num_format': '#,##0'
        })

        # Write header information
        row = 0

        # Company name - centered across all columns
        total_columns = len(self.region_ids) + 2  # Date column + region columns + total column
        sheet.merge_range(row, 0, row, total_columns - 1, head_office.name or '', title_format)
        row += 1

        # Company address - centered across all columns
        sheet.merge_range(row, 0, row, total_columns - 1, company_address, address_format)
        row += 1

        # Report title
        sheet.write(row, 0, "Region wise report", report_title_format)

        # Date range in top right
        month_name = calendar.month_name[month_int]
        date_range_text = f"Month of {month_name}-{year}"
        sheet.write(row, len(self.region_ids) + 1, date_range_text, date_range_format)
        row += 2

        # Column headers
        col = 0
        sheet.write(row, col, "Date", header_format)
        col += 1

        # Region headers with merged cell for "Region" label
        if len(self.region_ids) > 1:
            sheet.merge_range(row - 1, col, row - 1, col + len(self.region_ids) - 1, "Region", header_format)
        else:
            sheet.write(row - 1, col, "Region", header_format)

        for region in self.region_ids:
            sheet.write(row, col, region.name, header_format)
            col += 1

        sheet.write(row, col, "Total", header_format)
        row += 1

        # Data rows
        date_current = first_day
        region_totals = {region.id: 0.0 for region in self.region_ids}
        grand_total = 0.0
        days_count = 0

        while date_current <= last_day:
            col = 0
            sheet.write(row, col, date_current.strftime('%d-%b-%y'), date_cell_format)
            col += 1

            row_total = 0.0
            for region in self.region_ids:
                qty = report_data.get(date_current, {}).get(region.id, 0.0)
                if qty > 0:
                    sheet.write(row, col, qty, number_format)
                    row_total += qty
                    region_totals[region.id] += qty
                else:
                    sheet.write(row, col, '-', date_cell_format)
                col += 1

            # Row total
            if row_total > 0:
                sheet.write(row, col, row_total, number_format)
                grand_total += row_total
                days_count += 1
            else:
                sheet.write(row, col, '-', date_cell_format)

            row += 1
            date_current = date_current + timedelta(days=1)

        # Total row
        col = 0
        sheet.write(row, col, "Total", total_format)
        col += 1

        for region in self.region_ids:
            sheet.write(row, col, region_totals[region.id], total_number_format)
            col += 1

        sheet.write(row, col, grand_total, total_number_format)
        row += 1

        # Average row
        col = 0
        sheet.write(row, col, "Avg", avg_format)
        col += 1

        for region in self.region_ids:
            avg_val = region_totals[region.id] / days_count if days_count > 0 else 0
            sheet.write(row, col, avg_val, avg_number_format)
            col += 1

        avg_total = grand_total / days_count if days_count > 0 else 0
        sheet.write(row, col, avg_total, avg_number_format)

        # Adjust column widths
        sheet.set_column(0, 0, 12)  # Date column
        sheet.set_column(1, len(self.region_ids) + 1, 15)  # Region columns

        workbook.close()
        output.seek(0)
        file_data = output.read()
        output.close()

        # Create attachment
        filename = f"Region_Wise_Report_{month_name}_{year}.xlsx"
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

    def _get_report_data(self, from_date, to_date):
        """
        Get milk collection data grouped by date and region using ORM
        Returns: {date: {region_id: total_quantity}}
        """
        result = {}

        # Search milk collection lines with domain filters
        collection_lines = self.env['milk.collection.line'].sudo().search([
            ('milk_collection_id.date', '>=', from_date),
            ('milk_collection_id.date', '<=', to_date),
            ('milk_collection_id.region_id', 'in', self.region_ids.ids),
            ('state', '=', 'complete')
        ])

        # Group data by date and region
        for line in collection_lines:
            collection_date = line.milk_collection_id.date
            region_id = line.milk_collection_id.region_id.id
            quantity = line.quantity or 0.0

            # Initialize date key if not exists
            if collection_date not in result:
                result[collection_date] = {}

            # Initialize region key if not exists
            if region_id not in result[collection_date]:
                result[collection_date][region_id] = 0.0

            # Sum quantities
            result[collection_date][region_id] += quantity

        return result