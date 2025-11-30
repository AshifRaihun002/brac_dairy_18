from odoo import models, fields, api, _
from odoo.exceptions import UserError
from io import BytesIO
import logging
import base64
from datetime import datetime

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT
except ImportError:
    raise UserError(_("Python reportlab library not found. Please install it: pip install reportlab"))

_logger = logging.getLogger(__name__)


class FarmerWiseMonthlyDueWizard(models.TransientModel):
    _name = 'farmer.wise.monthly.due.wizard'
    _description = 'Farmer Wise Monthly Loan Due Report Wizard'

    from_date = fields.Date(string="From Date", required=True, default=fields.Date.context_today)
    to_date = fields.Date(string="To Date", required=True, default=fields.Date.context_today)
    farmer_ids = fields.Many2many(
        'res.partner',
        string="Farmers",
        domain="[('is_farmer', '=', True)]"
    )

    def action_export_pdf(self):
        """Export the Farmer Wise Monthly Loan Due Report to PDF"""
        self.ensure_one()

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

        if self.farmer_ids:
            domain.append(('partner_id', 'in', self.farmer_ids.ids))

        loans = self.env['loan.management'].sudo().search(domain, order='partner_id, cc_code')
        if not loans:
            raise UserError(_("No loan records found for the selected criteria!"))

        _logger.info(f"Found {len(loans)} loans for farmer summary report: {domain}")

        # Aggregate data by farmer
        farmer_data = {}
        for loan in loans:
            farmer_id = loan.partner_id.id
            if farmer_id not in farmer_data:
                farmer_data[farmer_id] = {
                    'farmer_code': loan.partner_id.chilling_center_producer_code or '',
                    'cc_name': loan.chilling_center_id.name or '',
                    'cc_code': loan.cc_code or '',
                    'farmer_name': loan.partner_id.name or '',
                    'installment_amount': 0.0,
                    'recovered_amount': 0.0,
                    'recovery_from_bill': 0.0,
                    'cash_receive': 0.0,
                }

            # Add installment amount (single value per loan, not accumulated)
            farmer_data[farmer_id]['installment_amount'] = float(loan.installment_amount or 0.0)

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
            farmer_data[farmer_id]['recovered_amount'] += not_adjusted_sum

            # Sum adjusted amounts (Recovery Amount Collected from Milk Bill)
            adjusted_sum = sum(float(inst.adjusted_amount or 0.0) for inst in installments)
            farmer_data[farmer_id]['recovery_from_bill'] += adjusted_sum

            # Add cash recovery amount
            farmer_data[farmer_id]['cash_receive'] += float(loan.total_cash_recovery_amount or 0.0)

        # Create PDF
        output = BytesIO()

        # Use landscape orientation for wide table
        doc = SimpleDocTemplate(
            output,
            pagesize=landscape(A4),
            rightMargin=30,
            leftMargin=30,
            topMargin=30,
            bottomMargin=30
        )

        # Container for PDF elements
        elements = []

        # Define styles
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=14,
            textColor=colors.black,
            spaceAfter=6,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )

        subtitle_style = ParagraphStyle(
            'CustomSubtitle',
            parent=styles['Normal'],
            fontSize=10,
            textColor=colors.black,
            spaceAfter=12,
            alignment=TA_CENTER,
            fontName='Helvetica'
        )

        # Company Name
        elements.append(Paragraph(head_office.name or 'Company Name', title_style))

        # Company Address
        company_address = ', '.join(filter(None, [
            head_office.street,
            head_office.city,
            head_office.state_id.name if head_office.state_id else None,
            head_office.zip
        ]))
        elements.append(Paragraph(company_address or '', subtitle_style))

        # Report Title
        elements.append(Paragraph('Farmer Wise Monthly Loan Due Report', title_style))

        # Date Range
        date_range = f"From {self.from_date.strftime('%d/%m/%Y')} To {self.to_date.strftime('%d/%m/%Y')}"
        elements.append(Paragraph(date_range, subtitle_style))
        elements.append(Spacer(1, 12))

        # Prepare table data
        table_data = []

        # Headers
        headers = [
            'Farmer Code',
            'CC Name',
            'CC Code',
            'Farmer Name',
            'Installment\nAmount Per\nMilk Bill',
            'Recovered\nAmount to be\nCollected',
            'Recovery\nAmount from\nMilk Bill',
            'Cash\nReceive',
            'Total Recovery\nAmount\nReceived',
            'Due\nAmount'
        ]
        table_data.append(headers)

        # Initialize totals
        total_installment_amount = 0.0
        total_recovered = 0.0
        total_recovery_from_bill = 0.0
        total_cash_receive = 0.0
        total_recovery_received = 0.0
        total_due_amount = 0.0

        # Add data rows
        for farmer_id, data in sorted(farmer_data.items(), key=lambda x: x[1]['farmer_name']):
            # Calculate Total Recovery Amount Received
            total_recovery = data['recovery_from_bill'] + data['cash_receive']
            due_amount = data['recovered_amount']

            row = [
                data['farmer_code'],
                data['cc_name'],
                data['cc_code'],
                data['farmer_name'],
                f"{data['installment_amount']:,.2f}",
                f"{data['recovered_amount']:,.2f}",
                f"{data['recovery_from_bill']:,.2f}",
                f"{data['cash_receive']:,.2f}",
                f"{total_recovery:,.2f}",
                f"{due_amount:,.2f}"
            ]
            table_data.append(row)

            # Add to totals
            total_installment_amount += data['installment_amount']
            total_recovered += data['recovered_amount']
            total_recovery_from_bill += data['recovery_from_bill']
            total_cash_receive += data['cash_receive']
            total_recovery_received += total_recovery
            total_due_amount += due_amount

        # Add totals row
        totals_row = [
            '',
            'TOTALS',
            '',
            '',
            f"{total_installment_amount:,.2f}",
            f"{total_recovered:,.2f}",
            f"{total_recovery_from_bill:,.2f}",
            f"{total_cash_receive:,.2f}",
            f"{total_recovery_received:,.2f}",
            f"{total_due_amount:,.2f}"
        ]
        table_data.append(totals_row)

        # Create table
        table = Table(table_data, repeatRows=1)

        # Table styling
        table_style = TableStyle([
            # Header style
            ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('TOPPADDING', (0, 0), (-1, 0), 8),

            # Data rows style
            ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -2), 8),
            ('ALIGN', (0, 1), (3, -2), 'LEFT'),
            ('ALIGN', (4, 1), (-1, -2), 'RIGHT'),
            ('VALIGN', (0, 1), (-1, -2), 'MIDDLE'),
            ('TOPPADDING', (0, 1), (-1, -2), 4),
            ('BOTTOMPADDING', (0, 1), (-1, -2), 4),

            # Totals row style
            ('BACKGROUND', (0, -1), (-1, -1), colors.Color(0.9, 0.9, 0.9)),
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, -1), (-1, -1), 9),
            ('ALIGN', (0, -1), (3, -1), 'LEFT'),
            ('ALIGN', (4, -1), (-1, -1), 'RIGHT'),

            # Grid
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('BOX', (0, 0), (-1, -1), 1, colors.black),
        ])

        table.setStyle(table_style)
        elements.append(table)

        # Build PDF
        doc.build(elements)
        output.seek(0)

        # Create attachment
        attachment = self.env['ir.attachment'].create({
            'name': f'farmer_wise_monthly_due_{self.from_date}_{self.to_date}.pdf',
            'type': 'binary',
            'datas': base64.b64encode(output.read()),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/pdf'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }