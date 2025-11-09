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
        """Generate Excel report"""
        if not self.from_date or not self.to_date:
            raise UserError(_("Please select From Date and To Date."))

        domain = [
            ('date', '>=', self.from_date),
            ('date', '<=', self.to_date),
            ('state', '=', 'confirmed')
        ]
        if self.chilling_center_id:
            domain.append(('chilling_center_id', '=', self.chilling_center_id.id))

        records = self.env['additional.addition.deduction'].search(domain)
        if not records:
            raise UserError(_("No Addition/Deduction records found for the selected criteria."))

        # Get dynamic head office info
        company = self.env.company
        head_office_address = f"{company.name}, {company.street or ''}, {company.city or ''}"
        if company.phone:
            head_office_address += f" | Phn: {company.phone}"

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

        # ====== Column widths ======
        sheet.set_column('A:A', 20)
        sheet.set_column('B:B', 20)
        sheet.set_column('C:C', 20)
        sheet.set_column('D:D', 25)
        sheet.set_column('E:E', 25)
        sheet.set_column('F:F', 15)
        sheet.set_column('G:G', 15)
        sheet.set_column('H:H', 15)
        sheet.set_column('I:I', 25)  # Remarks

        # ====== Report Header ======
        sheet.merge_range('A1:I1', "BRAC Dairy & Food Project", title_format)
        sheet.merge_range('A2:I2', head_office_address, subheader_format)
        sheet.merge_range('A3:I3', "Monthly Addition and Deduction Report", title_format)
        sheet.merge_range('A4:I4',
                          f"Date Range: {self.from_date.strftime('%d %B %Y')} to {self.to_date.strftime('%d %B %Y')}",
                          subheader_format)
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

        # ====== Data Rows ======
        row += 1
        total_addition = 0.0
        total_deduction = 0.0

        for rec in records:
            producer = rec.producer_id
            category = self._get_category(producer)
            addition_amt = rec.amount if rec.type == 'addition' else 0.0
            deduction_amt = rec.amount if rec.type == 'deduction' else 0.0
            total_addition += addition_amt
            total_deduction += deduction_amt

            # Alternate row color
            fmt_txt = alt_text_format if row % 2 == 0 else text_format
            fmt_num = alt_number_format if row % 2 == 0 else number_format

            sheet.write(row, 0, rec.chilling_center_id.name or '', fmt_txt)
            sheet.write(row, 1, rec.producer_code or '', fmt_txt)
            sheet.write(row, 2, producer.chilling_center_producer_code or '', fmt_txt)  # Legacy ID
            sheet.write(row, 3, producer.name or '', fmt_txt)
            sheet.write(row, 4, producer.collection_point_id.name or '', fmt_txt)       # Collection Point
            sheet.write(row, 5, category, fmt_txt)
            sheet.write(row, 6, rec.addition_type if rec.type == 'addition' else rec.deduction_type or '', fmt_txt)
            sheet.write(row, 7, addition_amt, fmt_num)
            sheet.write(row, 8, deduction_amt, fmt_num)
            row += 1

        # ====== Totals ======
        sheet.write(row, 6, "Grand Total", total_format)
        sheet.write(row, 7, total_addition, total_format)
        sheet.write(row, 8, total_deduction, total_format)

        workbook.close()
        output.seek(0)
        file_data = base64.b64encode(output.read())

        attachment = self.env['ir.attachment'].create({
            'name': f'Addition_Deduction_Report_{self.from_date}_{self.to_date}.xlsx',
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
