import io
import base64
from datetime import timedelta
from odoo import api, fields, models, _
from odoo.exceptions import UserError
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from collections import defaultdict

class MilkBillReportWizard(models.TransientModel):
    _name = 'milk.bill.report.wizard'
    _description = 'Member Passbook and Milk Bill Report Wizard'

    from_date = fields.Date(string="From Date", required=True)
    to_date = fields.Date(string="To Date", required=True)
    region_ids = fields.Many2many('region.region', string="Region", required=True)
    area_ids = fields.Many2many('area.area', string="Area")
    # Change cc_ids from Many2many to Many2one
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
        """Generate the Member Passbook and Milk Bill Report in PDF format."""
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
            ('state', '=', 'complete'),
        ]

        if self.region_ids:
            domain.append(('milk_collection_id.region_id', 'in', self.region_ids.ids))
        if self.area_ids:
            domain.append(('milk_collection_id.area_id', 'in', self.area_ids.ids))
        if self.cc_ids:
            domain.append(('chilling_center_id', '=', self.cc_ids.id))
        if self.collection_point_ids:
            domain.append(('milk_collection_id.warehouse_id', 'in', self.collection_point_ids.ids))

        # Get all collection lines
        collection_lines = self.env['milk.collection.line'].sudo().search(domain)
        collection_lines = collection_lines.sorted(key=lambda l: (l.partner_id.id, l.milk_collection_id.date))

        # Group by partner
        partners_data = {}
        for line in collection_lines:
            partner_id = line.partner_id.id
            if partner_id not in partners_data:
                partners_data[partner_id] = {
                    'partner': line.partner_id,
                    'lines': [],
                    'chilling_center': line.chilling_center_id,
                    'warehouse': line.milk_collection_id.warehouse_id  # Updated to use warehouse from milk.collection
                }
            partners_data[partner_id]['lines'].append(line)

        # Generate PDF
        output = io.BytesIO()
        self._generate_pdf(output, head_office, partners_data)
        output.seek(0)

        # Create attachment
        attachment = self.env['ir.attachment'].create({
            'name': f'Member_Passbook_Report_{self.from_date}_{self.to_date}.pdf',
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

    def _generate_pdf(self, output, head_office, partners_data):
        """Generate PDF document with all partner reports."""
        doc = SimpleDocTemplate(
            output,
            pagesize=A4,
            rightMargin=10 * mm,
            leftMargin=10 * mm,
            topMargin=10 * mm,
            bottomMargin=10 * mm
        )

        story = []

        for idx, (partner_id, data) in enumerate(partners_data.items()):
            if idx > 0:
                story.append(PageBreak())

            partner_story = self._create_partner_report(head_office, data)
            story.extend(partner_story)

        doc.build(story)

    def _create_partner_report(self, head_office, partner_data):
        """Create report for a single partner."""

        story = []
        partner = partner_data['partner']
        lines = partner_data['lines']
        chilling_center = partner_data['chilling_center']
        warehouse = partner_data['warehouse']

        # Define styles
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=14,
            textColor=colors.black,
            spaceAfter=3,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )

        subtitle_style = ParagraphStyle(
            'CustomSubtitle',
            parent=styles['Normal'],
            fontSize=9,
            textColor=colors.black,
            spaceAfter=10,
            alignment=TA_CENTER,
            fontName='Helvetica'
        )

        # Company header
        company_address = head_office.street or ''
        if head_office.city:
            company_address += ', ' + head_office.city
        if head_office.state_id:
            company_address += ', ' + head_office.state_id.name

        story.append(Paragraph(head_office.name or 'BRAC Dairy&Food Project', title_style))
        story.append(Paragraph(company_address, subtitle_style))
        story.append(Paragraph('<b>Member Passbook and Milk Bill</b>', title_style))
        story.append(Spacer(1, 5 * mm))

        # Bill information table - Left side
        period_str = f"{self.from_date.strftime('%d.%m.%Y')} - {self.to_date.strftime('%d.%m.%Y')}"

        left_info_data = [
            ['Bill No :', ''],
            ['Period :', period_str],
        ]

        left_info_table = Table(left_info_data, colWidths=[25 * mm, 60 * mm])
        left_info_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 5),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))

        # Bill information table - Right side (red bordered)
        region_name = chilling_center.area_id.region_id.name if chilling_center and chilling_center.area_id and chilling_center.area_id.region_id else ''
        area_name = chilling_center.area_id.name if chilling_center and chilling_center.area_id else ''

        right_info_data = [
            ['CC Name And Code:', chilling_center.name if chilling_center else ''],
            ['Collection Point:', warehouse.name if warehouse else ''],
            ['Name and Code :', partner.name or ''],
            ['Region :', region_name],
            ['Area :', area_name],
        ]

        right_info_table = Table(right_info_data, colWidths=[38 * mm, 47 * mm])
        right_info_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, -1), 2, colors.black),
            ('LEFTPADDING', (0, 0), (-1, -1), 5),
            ('RIGHTPADDING', (0, 0), (-1, -1), 5),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))

        # Combine left and right info tables
        combined_info_data = [[left_info_table, right_info_table]]
        combined_info_table = Table(combined_info_data, colWidths=[85 * mm, 85 * mm])
        combined_info_table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ]))

        story.append(combined_info_table)
        story.append(Spacer(1, 5 * mm))

        # Group lines by date and shift (using milk_collection_id.date instead of collection_date)
        date_groups = defaultdict(lambda: {
            'shift': '',
            'quantity': 0,
            'clr': 0,
            'fat': 0,
            'snf': 0,
            'rate': 0,
            'value': 0,
            'litre1': 0,
            'litre2': 0,
            'commission': 0,
            'carrying': 0,
            'count': 0
        })

        for line in lines:
            key = (line.milk_collection_id.date, line.milk_collection_id.shift)  # Using date from milk.collection
            date_groups[key]['shift'] = line.milk_collection_id.shift
            date_groups[key]['quantity'] += line.quantity or 0
            date_groups[key]['clr'] += line.clr or 0  # Summation of CLR
            date_groups[key]['fat'] += line.fat or 0  # Summation of Fat
            date_groups[key]['snf'] += line.snf or 0  # Summation of SNF
            date_groups[key]['rate'] += line.rate_per_ltr or 0
            date_groups[key]['value'] += line.amount or 0
            date_groups[key]['commission'] += line.commission_amount or 0
            date_groups[key]['carrying'] += line.carrying_amount or 0
            date_groups[key]['count'] += 1

        # Main data table - Updated structure without empty columns
        table_data = [
            ['Date', 'Shift', 'Qty\n(litre)', 'CLR\n(%)', 'Fat\n(%)', 'SNF\n(%)', 'RATE\n(BDT)', 'VALUE\n(BDT)',
             'Litre', 'Litre\nSNF', 'Qty\n(litre)', 'VALUE\n(BDT)']
        ]

        total_qty = 0
        total_value = 0
        total_commission = 0
        total_carrying = 0
        total_litre1 = 0
        total_litre2 = 0
        total_clr = 0
        total_fat = 0
        total_snf = 0

        # Sort by date
        for (date, shift), data in sorted(date_groups.items()):
            # Calculate litre values (these are examples, adjust based on your business logic)
            litre1 = data['commission']  # Replace with actual calculation
            litre2 = data['carrying']  # Replace with actual calculation

            row = [
                date.strftime('%d') if date else '',
                shift.upper() if shift else '',
                f"{data['quantity']:.1f}",
                f"{data['clr']:.1f}",  # Show summation of CLR
                f"{data['fat']:.1f}",  # Show summation of Fat
                f"{data['snf']:.3f}",  # Show summation of SNF
                f"{data['rate']:.2f}",
                f"{data['value']:.2f}",
                f"{litre1:.2f}",
                f"{litre2:.2f}",
                f"{data['quantity']:.1f}",
                f"{data['value']:.2f}"
            ]
            table_data.append(row)

            total_qty += data['quantity']
            total_value += data['value']
            total_commission += data['commission']
            total_carrying += data['carrying']
            total_litre1 += litre1
            total_litre2 += litre2
            total_clr += data['clr']
            total_fat += data['fat']
            total_snf += data['snf']

        # Total row
        table_data.append([
            'TOTAL', '', f"{total_qty:.1f}", f"{total_clr:.1f}", f"{total_fat:.1f}", f"{total_snf:.3f}", '', f"{total_value:.2f}",
            f"{total_litre1:.2f}", f"{total_litre2:.2f}", f"{total_qty:.1f}", f"{total_value:.2f}"
        ])

        # Create table with better proportions
        col_widths = [15 * mm, 12 * mm, 14 * mm, 12 * mm, 11 * mm, 13 * mm, 15 * mm, 18 * mm, 13 * mm, 13 * mm, 14 * mm,
                      20 * mm]
        data_table = Table(table_data, colWidths=col_widths)

        data_table.setStyle(TableStyle([
            # Header row styling
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 8),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('VALIGN', (0, 0), (-1, 0), 'MIDDLE'),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#D3D3D3')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),

            # Data rows styling
            ('FONTNAME', (0, 1), (-1, -2), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -2), 8),
            ('ALIGN', (2, 1), (-1, -2), 'RIGHT'),
            ('ALIGN', (0, 1), (1, -2), 'CENTER'),

            # Total row styling
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, -1), (-1, -1), 8),
            ('ALIGN', (0, -1), (-1, -1), 'RIGHT'),
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#E8E8E8')),

            ('LEFTPADDING', (0, 0), (-1, -1), 3),
            ('RIGHTPADDING', (0, 0), (-1, -1), 3),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))

        story.append(data_table)
        story.append(Spacer(1, 5 * mm))

        # Additions and Deductions table
        additions_deductions = [
            ['ADDITIONS', '', '', 'DEDUCTIONS', ''],
            [f'1 Commission', f'{total_commission:.2f}', '', f'TOTAL ADDITIONS',
             f'{total_commission + total_carrying:.2f}'],
            [f'2 Carrying Cost', f'{total_carrying:.2f}', '', f'TOTAL DEDUCTIONS', '0.00'],
            ['TOTAL', f'{total_commission + total_carrying:.2f}', '', '', ''],
        ]

        add_ded_table = Table(additions_deductions, colWidths=[40 * mm, 25 * mm, 10 * mm, 40 * mm, 25 * mm])
        add_ded_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 3), (0, 3), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
            ('ALIGN', (4, 0), (4, -1), 'RIGHT'),
            ('GRID', (0, 0), (1, -1), 0.5, colors.black),
            ('GRID', (3, 0), (4, -1), 0.5, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 3),
            ('RIGHTPADDING', (0, 0), (-1, -1), 3),
        ]))

        story.append(add_ded_table)
        story.append(Spacer(1, 5 * mm))

        # Net payable
        net_payable = total_value + total_commission + total_carrying
        net_payable_text = f'<b>NET PAYABLE : BDT {net_payable:.2f}</b>'
        net_style = ParagraphStyle('NetPayable', parent=styles['Normal'], fontSize=10,
                                   fontName='Helvetica-Bold', alignment=TA_LEFT)
        story.append(Paragraph(net_payable_text, net_style))
        story.append(Spacer(1, 5 * mm))

        # Credit note table with dotted border
        credit_data = [
            [f'A Sum of BDT {net_payable:.2f}', 'is being credited in'],
            ["You'r A/C.", 'bank of'],
            ['No.', 'Branch'],
        ]

        credit_table = Table(credit_data, colWidths=[85 * mm, 85 * mm])
        credit_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('LINEABOVE', (0, 0), (-1, 0), 1.5, colors.black, None, (2, 2)),  # Dotted top border
            ('LINEBELOW', (0, -1), (-1, -1), 1.5, colors.black, None, (2, 2)),  # Dotted bottom border
            ('LINEBEFORE', (0, 0), (0, -1), 1.5, colors.black, None, (2, 2)),  # Dotted left border
            ('LINEAFTER', (-1, 0), (-1, -1), 1.5, colors.black, None, (2, 2)),  # Dotted right border
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))

        story.append(credit_table)
        story.append(Spacer(1, 10 * mm))

        # Signature section
        signature_data = [
            ['Signature :', '', 'Signature :', '', 'Signature :', ''],
            ['Name :', '', 'Name :', '', 'Name :', ''],
            ['Receiver :', '', 'Manager CC :', '', 'Area Manager :', ''],
            ['Date :', f'{self.to_date.strftime("%d/%m/%y")}', 'Date :', f'{self.to_date.strftime("%d/%m/%y")}',
             'Date :', f'{self.to_date.strftime("%d/%m/%y")}'],
        ]

        signature_table = Table(signature_data, colWidths=[25 * mm, 30 * mm, 25 * mm, 30 * mm, 30 * mm, 30 * mm])
        signature_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 3),
            ('RIGHTPADDING', (0, 0), (-1, -1), 3),
        ]))

        story.append(signature_table)

        return story

    @api.constrains('from_date', 'to_date')
    def _check_dates(self):
        for record in self:
            if record.from_date and record.to_date:
                if record.from_date > record.to_date:
                    raise UserError("From Date cannot be greater than To Date!")