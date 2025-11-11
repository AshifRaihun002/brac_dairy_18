from odoo import models, fields, api, _
from odoo.exceptions import UserError
import io, base64, xlsxwriter


class MonthlyAdditionDeductionReportWizard(models.TransientModel):
    _name = 'monthly.addition.deduction.report.wizard'
    _description = "Monthly Addition and Deduction Report Wizard"

    from_date = fields.Date(string="From Date", required=True)
    to_date = fields.Date(string="To Date", required=True)
    chilling_center_id = fields.Many2one(
        'res.company',
        string="Chilling Center",
        domain="[('is_chilling_center', '=', True)]"
    )

    def _get_category(self, producer):
        """Return category name based on producer flags"""
        if not producer:
            return ''
        if getattr(producer, 'is_farmer', False):
            return 'Farmer'
        elif getattr(producer, 'is_society_manager', False):
            return 'Society Manager'
        return 'Other'

    def action_export_excel(self):
        """Generate Monthly Addition and Deduction Excel report"""
        if not self.from_date or not self.to_date:
            raise UserError(_("Please select From Date and To Date."))

        # Fetch confirmed milk collection lines in the date range
        domain = [
            ('collection_date', '>=', self.from_date),
            ('collection_date', '<=', self.to_date),
            ('state', '=', 'complete')
        ]
        if self.chilling_center_id:
            domain.append(('chilling_center_id', '=', self.chilling_center_id.id))

        lines = self.env['milk.collection.line'].search(domain)
        if not lines:
            raise UserError(_("No milk collection records found for the selected criteria."))

        # ====== Head Office Info ======
        head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)
        if not head_office:
            raise UserError(_("No Head Office company found!"))

        # Combine address fields safely
        address_parts = [
            head_office.street or "",
            head_office.street2 or "",
            head_office.city or "",
            head_office.state_id.name or ""
        ]
        address = ", ".join([p for p in address_parts if p])
        if head_office.phone:
            address += f" | Phn: {head_office.phone}"

        # ====== Excel Setup ======
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet("Addition Deduction Report")

        # ====== Styles ======
        title_format = workbook.add_format({'bold': True, 'font_size': 14, 'align': 'center'})
        subheader_format = workbook.add_format({'italic': True, 'font_size': 10, 'align': 'center'})
        header_format = workbook.add_format({'bold': True, 'bg_color': '#D3D3D3',
                                             'border': 1, 'align': 'center', 'valign': 'vcenter'})
        text_format = workbook.add_format({'border': 1, 'align': 'left'})
        number_format = workbook.add_format({'border': 1, 'align': 'right'})
        alt_text_format = workbook.add_format({'border': 1, 'align': 'left', 'bg_color': '#F9F9F9'})
        alt_number_format = workbook.add_format({'border': 1, 'align': 'right', 'bg_color': '#F9F9F9'})
        total_format = workbook.add_format({'bold': True, 'border': 1, 'bg_color': '#E2EFDA', 'align': 'right'})

        # ====== Column Widths ======
        sheet.set_column('A:I', 20)

        # ====== Report Header ======
        sheet.merge_range('A1:I1', head_office.name or '', title_format)
        sheet.merge_range('A2:I2', address or '', subheader_format)
        sheet.merge_range('A3:I3', "Monthly Addition and Deduction Report", title_format)
        sheet.merge_range(
            'A4:I4',
            f"Date Range: {self.from_date.strftime('%d %b %Y')} to {self.to_date.strftime('%d %b %Y')}",
            subheader_format
        )
        if self.chilling_center_id:
            sheet.merge_range('A5:I5', f"Chilling Center: {self.chilling_center_id.name}", subheader_format)

        row = 7

        # ====== Table Headers ======
        headers = [
            "CC Name", "Producer Code", "Legacy ID", "Producer Name",
            "Collection Point", "Category", "Adjustment Type",
            "Addition Amount", "Deduction Amount"
        ]
        for col, h in enumerate(headers):
            sheet.write(row, col, h, header_format)

        row += 1
        total_addition = 0.0
        total_deduction = 0.0

        # ====== Data Rows ======
        for line in lines:
            producer = line.partner_id
            category = self._get_category(producer)
            carrying_amt = line.carrying_amount
            commission_amt = line.commission_amount

            # Determine which adjustment applies
            if carrying_amt > 0:
                adj_type = "Carrying Cost"
                addition_amt = carrying_amt
            elif commission_amt > 0:
                adj_type = "Commission"
                addition_amt = commission_amt
            else:
                adj_type = ""
                addition_amt = 0.0

            deduction_amt = 0.0  # Extend if deduction logic is added later
            total_addition += addition_amt
            total_deduction += deduction_amt

            fmt_txt = alt_text_format if row % 2 == 0 else text_format
            fmt_num = alt_number_format if row % 2 == 0 else number_format

            sheet.write(row, 0, line.chilling_center_id.name or '', fmt_txt)
            sheet.write(row, 1, line.producer_code or '', fmt_txt)
            sheet.write(row, 2, producer.chilling_center_producer_code or '', fmt_txt)
            sheet.write(row, 3, producer.name or '', fmt_txt)
            sheet.write(row, 4, line.warehouse_id.name or '', fmt_txt)
            sheet.write(row, 5, category, fmt_txt)
            sheet.write(row, 6, adj_type, fmt_txt)
            sheet.write(row, 7, addition_amt, fmt_num)
            sheet.write(row, 8, deduction_amt, fmt_num)
            row += 1

        # ====== Totals ======
        sheet.write(row, 6, "Grand Total", total_format)
        sheet.write(row, 7, total_addition, total_format)
        sheet.write(row, 8, total_deduction, total_format)

        # ====== Finalize ======
        workbook.close()
        output.seek(0)
        file_data = base64.b64encode(output.read())

        attachment = self.env['ir.attachment'].create({
            'name': f'Monthly_Addition_Deduction_Report_{self.from_date}_{self.to_date}.xlsx',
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
