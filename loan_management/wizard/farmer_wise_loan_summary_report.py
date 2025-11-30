from odoo import models, fields, _
from odoo.exceptions import UserError
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
import io, base64


class LoanFarmerSummaryWizard(models.TransientModel):
    _name = 'loan.farmer.summary.wizard'
    _description = 'Farmer-wise Loan Summary Report Wizard'

    date = fields.Date(string="As on Date", required=True, default=fields.Date.context_today)
    chilling_center_ids = fields.Many2many(
        'res.company',
        string="Chilling Centers",
        domain="[('is_chilling_center', '=', True)]",
    )

    def action_export_pdf(self):
        if not self.date:
            raise UserError(_("Please select a date."))

        domain = ['|',
                  ('state', '=', 'disburse'),
                  ('state', '=', 'approve'),
                  ('installment_start_date', '<=', self.date),
                  ('loan_type', '=', 'external')]
        if self.chilling_center_ids:
            domain.append(('chilling_center_id', 'in', self.chilling_center_ids.ids))

        loans = self.env['loan.management'].search(domain)
        if not loans:
            raise UserError(_("No loans found for the given filters."))

        # --- PDF Setup ---
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), topMargin=40, bottomMargin=30, leftMargin=30, rightMargin=30)
        elements = []
        styles = getSampleStyleSheet()
        title_style = styles['Heading2']
        normal_style = styles['Normal']

        # --- Head Office Info ---
        head_office = self.env['res.company'].search([('is_head_office', '=', True)], limit=1)
        ho_address = ''
        if head_office:
            ho_address = ', '.join(filter(None, [
                head_office.street,
                head_office.city,
                head_office.state_id.name,
                head_office.country_id.name
            ]))

        # --- Header Section ---
        elements.append(Paragraph("<b>BRAC Dairy & Food Project</b>", title_style))
        elements.append(Paragraph(f"Head Office: {ho_address}", normal_style))
        elements.append(Paragraph("<b>Farmer-wise Loan Summary Report</b>", title_style))
        elements.append(Paragraph(f"As on Date: {self.date}", normal_style))
        if self.chilling_center_ids:
            cc_names = ', '.join(self.chilling_center_ids.mapped('name'))
            elements.append(Paragraph(f"Chilling Centers: {cc_names}", normal_style))
        elements.append(Spacer(1, 12))

        # --- Grouping Data ---
        grouped_data = {}
        for loan in loans:
            key = loan.chilling_center_id.id
            if key not in grouped_data:
                grouped_data[key] = {
                    'cc_name': loan.chilling_center_id.name or '',
                    'cc_code': loan.chilling_center_id.cc_code or '',
                    'loans': {}
                }

            partner = loan.partner_id
            if partner.id not in grouped_data[key]['loans']:
                grouped_data[key]['loans'][partner.id] = {
                    'farmer_code': partner.producer_code or '',
                    'legacy_id': partner.chilling_center_producer_code or '',
                    'farmer_name': partner.display_name or '',
                    'principal': 0.0,
                    'interest': 0.0,
                    'recovery': 0.0,
                    'remaining': 0.0,
                }

            # Sum by farmer
            grouped_data[key]['loans'][partner.id]['principal'] += loan.principle_amount or 0.0
            grouped_data[key]['loans'][partner.id]['interest'] += loan.total_interest or 0.0
            grouped_data[key]['loans'][partner.id]['recovery'] += loan.total_adjusted_amount or 0.0
            grouped_data[key]['loans'][partner.id]['remaining'] += loan.remaining_amount or 0.0

        # --- Build Report Table per CC ---
        grand_principal = grand_interest = grand_recovery = grand_remaining = 0.0

        for cc_id, data in grouped_data.items():
            elements.append(Paragraph(
                f"<b>CC Name:</b> {data['cc_name']} | <b>CC Code:</b> {data['cc_code']}",
                styles['Heading4']
            ))
            elements.append(Spacer(1, 6))

            # Adjusted column widths for better layout
            col_widths = [40, 75, 80, 160, 85, 85, 90, 95]

            table_data = [[
                'S.No', 'Legacy ID', 'Farmer Code', 'Farmer Name',
                'Principal Amount', 'Interest Amount', 'Recovery Amount', 'Remaining Amount'
            ]]
            cc_principal = cc_interest = cc_recovery = cc_remaining = 0.0

            for idx, loan_data in enumerate(data['loans'].values(), start=1):
                table_data.append([
                    idx,
                    loan_data['legacy_id'],
                    loan_data['farmer_code'],
                    loan_data['farmer_name'],
                    f"{loan_data['principal']:.2f}",
                    f"{loan_data['interest']:.2f}",
                    f"{loan_data['recovery']:.2f}",
                    f"{loan_data['remaining']:.2f}",
                ])
                cc_principal += loan_data['principal']
                cc_interest += loan_data['interest']
                cc_recovery += loan_data['recovery']
                cc_remaining += loan_data['remaining']

            # Subtotal row
            table_data.append(['', '', '', 'Subtotal',
                               f"{cc_principal:.2f}",
                               f"{cc_interest:.2f}",
                               f"{cc_recovery:.2f}",
                               f"{cc_remaining:.2f}"])

            grand_principal += cc_principal
            grand_interest += cc_interest
            grand_recovery += cc_recovery
            grand_remaining += cc_remaining

            t = Table(table_data, colWidths=col_widths)
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightblue),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('ALIGN', (4, 1), (-1, -1), 'RIGHT'),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('BACKGROUND', (0, -1), (-1, -1), colors.whitesmoke),
                ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ]))
            elements.append(t)
            elements.append(Spacer(1, 12))

        # --- Grand Total ---
        elements.append(Paragraph("<b>GRAND TOTAL</b>", styles['Heading4']))
        total_table = Table([
            ['Principal', 'Interest', 'Recovery', 'Remaining'],
            [f"{grand_principal:.2f}",
             f"{grand_interest:.2f}",
             f"{grand_recovery:.2f}",
             f"{grand_remaining:.2f}"]
        ], colWidths=[120, 120, 120, 120])
        total_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.lavender),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ]))
        elements.append(total_table)

        # --- Generate PDF ---
        doc.build(elements)
        pdf = base64.b64encode(buffer.getvalue())
        buffer.close()

        attachment = self.env['ir.attachment'].create({
            'name': f'Farmer_Loan_Summary_{self.date}.pdf',
            'type': 'binary',
            'datas': pdf,
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/pdf',
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }
