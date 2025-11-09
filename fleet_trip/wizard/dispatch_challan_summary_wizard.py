from odoo import models, fields, api
from odoo.exceptions import UserError
import io
import base64
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT


class DispatchChallanSummaryWizard(models.TransientModel):
    _name = "dispatch.challan.summary.wizard"
    _description = "Dispatch Challan Summary Report Wizard"

    transfer_date = fields.Date(string="Transfer Date", required=True)
    trip_id = fields.Many2one('fleet.trip', string="Trip", required=True)

    def action_generate_report(self):
        # Get head office details
        head_office = self.env['res.company'].sudo().search([
            ('is_head_office', '=', True)
        ], limit=1)

        if not head_office:
            raise UserError("No Head Office company found!")

        company_address = head_office.street or ''
        if head_office.city:
            company_address += ', ' + head_office.city
        if head_office.state_id:
            company_address += ', ' + head_office.state_id.name

        # Get the selected trip
        trip = self.trip_id

        # Get driver name from trip
        driver_name = trip.driver_id.name if trip.driver_id else ''

        # Get tanker/vehicle number from trip
        tanker_no = trip.vehicle_id.license_plate if trip.vehicle_id else ''
        # Get milk transfer records for the selected date
        transfers = trip.milk_transfer_ids.filtered(
            lambda t: t.transfer_date == self.transfer_date
        )

        if not transfers:
            raise UserError("No milk transfer records found for the selected trip and date!")

        # Create PDF
        output = io.BytesIO()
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
            spaceAfter=6,
            alignment=TA_CENTER,
            fontName='Helvetica'
        )

        info_style = ParagraphStyle(
            'InfoStyle',
            parent=styles['Normal'],
            fontSize=9,
            textColor=colors.black,
            fontName='Helvetica'
        )

        elements.append(Paragraph(head_office.name, title_style))
        elements.append(Paragraph(f'Head Office: {company_address}', subtitle_style))
        elements.append(Paragraph('Dispatch Challan Summary Report', title_style))
        elements.append(Spacer(1, 0.1 * inch))

        # Add date
        date_text = f"Date: {self.transfer_date.strftime('%d-%b-%Y')}"
        elements.append(Paragraph(date_text, subtitle_style))
        elements.append(Spacer(1, 0.2 * inch))

        # Get first CC entry time (earliest tanker_in_time from transfers)
        first_entry_time = ''
        if transfers:
            earliest_transfer = transfers.sorted(lambda t: t.tanker_in_time or fields.Datetime.now())[0]
            if earliest_transfer.tanker_in_time:
                first_time = fields.Datetime.context_timestamp(self, earliest_transfer.tanker_in_time)
                first_entry_time = first_time.strftime('%d-%b-%Y %I:%M:%S %p')

        # Add tanker and driver info table
        current_time = datetime.now().strftime('%d-%b-%Y %I:%M:%S %p')
        info_data = [
            ['Tanker No.: ' + tanker_no, '', f'Driver Name: {driver_name}', '',
             f'First CC Entry Date and Time: {first_entry_time or current_time}'],
            ['', '', '', '', f'Print Date & Time: {current_time}']
        ]

        info_table = Table(info_data, colWidths=[1.2 * inch, 2 * inch, 1.2 * inch, 2 * inch, 3 * inch])
        info_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('ALIGN', (2, 0), (2, -1), 'LEFT'),
            ('ALIGN', (4, 0), (4, -1), 'RIGHT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))

        elements.append(info_table)
        elements.append(Spacer(1, 0.15 * inch))

        # Prepare table data
        table_data = []

        # Header row 1 - Main headers with proper structure (using Paragraph for wrapping)
        header_style = ParagraphStyle(
            'HeaderStyle',
            parent=styles['Normal'],
            fontSize=8,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold',
            leading=9
        )

        header_row1 = [
            Paragraph('CC Name', header_style),
            Paragraph('IN TIME-OUT TIME', header_style),
            Paragraph('FC', header_style), '', '',  # FC header spans 3 columns
            Paragraph('MC', header_style), '', '',  # MC header spans 3 columns
            Paragraph('RC', header_style), '', '',  # RC header spans 3 columns
            Paragraph('Total', header_style),
            Paragraph('Challan No', header_style),
            Paragraph('Received Lock No', header_style),
            Paragraph('Send Lock No.', header_style),
            Paragraph('Outlet Seal No', header_style),
            Paragraph('Remarks', header_style)
        ]

        # Header row 2 - Subheaders
        header_row2 = [
            '',  # CC Name (merged with row above)
            '',  # IN TIME (merged with row above)
            'Qty', 'Fat', 'Clr',  # FC subheaders
            'Qty', 'Fat', 'Clr',  # MC subheaders
            'Qty', 'Fat', 'Clr',  # RC subheaders
            '',  # Total (merged with row above)
            '',  # Challan No (merged with row above)
            '',  # Received Lock No (merged with row above)
            '',  # Send Lock No (merged with row above)
            '',  # Outlet Seal No (merged with row above)
            ''  # Remarks (merged with row above)
        ]

        table_data.append(header_row1)
        table_data.append(header_row2)

        # Initialize totals
        total_fc_qty = 0
        total_fc_fat = 0
        total_fc_clr = 0
        total_mc_qty = 0
        total_mc_fat = 0
        total_mc_clr = 0
        total_rc_qty = 0
        total_rc_fat = 0
        total_rc_clr = 0
        grand_total = 0

        # Add data rows - sorted by chilling center
        sorted_transfers = transfers.sorted(lambda t: (t.transfer_date, t.chilling_center_id.name or ''))

        for transfer in sorted_transfers:
            # Format time range
            time_range = ''
            if transfer.tanker_in_time:
                in_time = fields.Datetime.context_timestamp(self, transfer.tanker_in_time)
                time_range = in_time.strftime('%I:%M %p')
            if transfer.tanker_out_time:
                out_time = fields.Datetime.context_timestamp(self, transfer.tanker_out_time)
                time_range += f'-{out_time.strftime("%I:%M %p")}'

            # Calculate row total
            row_total = transfer.chamber_fc_quantity_ltr + transfer.chamber_mc_quantity_ltr + transfer.chamber_rc_quantity_ltr
            grand_total += row_total

            # Calculate totals for FC
            if transfer.chamber_fc_quantity_ltr > 0:
                total_fc_qty += transfer.chamber_fc_quantity_ltr
                total_fc_fat += transfer.fat_chilling
                total_fc_clr += transfer.clr_chilling

            # Calculate totals for MC
            if transfer.chamber_mc_quantity_ltr > 0:
                total_mc_qty += transfer.chamber_mc_quantity_ltr
                total_mc_fat += transfer.fat_chilling
                total_mc_clr += transfer.clr_chilling

            # Calculate totals for RC
            if transfer.chamber_rc_quantity_ltr > 0:
                total_rc_qty += transfer.chamber_rc_quantity_ltr
                total_rc_fat += transfer.fat_chilling
                total_rc_clr += transfer.clr_chilling

            # Prepare Received Lock Numbers (comma-separated)
            received_locks = []
            if transfer.chamber_fc_received_lock_no:
                received_locks.append(transfer.chamber_fc_received_lock_no)
            if transfer.chamber_mc_received_lock_no:
                received_locks.append(transfer.chamber_mc_received_lock_no)
            if transfer.chamber_rc_received_lock_no:
                received_locks.append(transfer.chamber_rc_received_lock_no)
            received_lock_str = ', '.join(received_locks)

            # Prepare Send Lock Numbers (comma-separated)
            send_locks = []
            if transfer.chamber_fc_sended_lock_no:
                send_locks.append(transfer.chamber_fc_sended_lock_no)
            if transfer.chamber_mc_sended_lock_no:
                send_locks.append(transfer.chamber_mc_sended_lock_no)
            if transfer.chamber_rc_sended_lock_no:
                send_locks.append(transfer.chamber_rc_sended_lock_no)
            send_lock_str = ', '.join(send_locks)

            # Prepare Outlet Seal Numbers (comma-separated)
            outlet_seals = []
            if transfer.chamber_outlet_sended_lock_no:
                outlet_seals.append(transfer.chamber_outlet_sended_lock_no)
            if transfer.chamber_outlet_received_lock_no:
                outlet_seals.append(transfer.chamber_outlet_received_lock_no)
            outlet_seal_str = ', '.join(outlet_seals)

            row = [
                transfer.chilling_center_id.name or '',
                time_range,
                # FC columns
                f'{transfer.chamber_fc_quantity_ltr:.2f}' if transfer.chamber_fc_quantity_ltr > 0 else '',
                f'{transfer.fat_chilling:.3f}' if transfer.chamber_fc_quantity_ltr > 0 else '',
                f'{transfer.clr_chilling:.2f}' if transfer.chamber_fc_quantity_ltr > 0 else '',
                # MC columns
                f'{transfer.chamber_mc_quantity_ltr:.2f}' if transfer.chamber_mc_quantity_ltr > 0 else '',
                f'{transfer.fat_chilling:.3f}' if transfer.chamber_mc_quantity_ltr > 0 else '',
                f'{transfer.clr_chilling:.2f}' if transfer.chamber_mc_quantity_ltr > 0 else '',
                # RC columns
                f'{transfer.chamber_rc_quantity_ltr:.2f}' if transfer.chamber_rc_quantity_ltr > 0 else '',
                f'{transfer.fat_chilling:.3f}' if transfer.chamber_rc_quantity_ltr > 0 else '',
                f'{transfer.clr_chilling:.2f}' if transfer.chamber_rc_quantity_ltr > 0 else '',
                # Total column (calculated)
                f'{row_total:.2f}' if row_total > 0 else '',
                transfer.name or '',
                received_lock_str,
                send_lock_str,
                outlet_seal_str,
                transfer.remarks or ''
            ]
            table_data.append(row)

        # Add Total row with separate totals for each column
        total_row = [
            'Total (Liters)',
            '',
            # FC totals
            f'{total_fc_qty:.2f}',
            f'{total_fc_fat:.3f}',
            f'{total_fc_clr:.2f}',
            # MC totals
            f'{total_mc_qty:.2f}',
            f'{total_mc_fat:.3f}',
            f'{total_mc_clr:.2f}',
            # RC totals
            f'{total_rc_qty:.2f}',
            f'{total_rc_fat:.3f}',
            f'{total_rc_clr:.2f}',
            # Grand total (sum of all row totals)
            f'{grand_total:.2f}',
            '', '', '', '', ''
        ]
        table_data.append(total_row)

        # Create table with appropriate column widths
        col_widths = [
            0.85 * inch,  # CC Name
            1.0 * inch,  # Time
            0.45 * inch, 0.45 * inch, 0.45 * inch,  # FC
            0.45 * inch, 0.45 * inch, 0.45 * inch,  # MC
            0.45 * inch, 0.45 * inch, 0.45 * inch,  # RC
            0.5 * inch,  # Total
            1.15 * inch,  # Challan No
            0.95 * inch,  # Received Lock
            0.95 * inch,  # Send Lock
            0.9 * inch,  # Outlet
            0.65 * inch  # Remarks
        ]

        table = Table(table_data, colWidths=col_widths, repeatRows=2)

        # Define table style
        table_style = TableStyle([
            # Header row 1 background
            ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
            ('BACKGROUND', (0, 1), (-1, 1), colors.lightgrey),

            # Header text styling
            ('TEXTCOLOR', (0, 0), (-1, 1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('FONTNAME', (0, 0), (-1, 1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 1), 8),

            # Grid
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),

            # Span main headers
            ('SPAN', (0, 0), (0, 1)),  # CC Name
            ('SPAN', (1, 0), (1, 1)),  # IN TIME-OUT TIME
            ('SPAN', (2, 0), (4, 0)),  # FC (spans 3 columns)
            ('SPAN', (5, 0), (7, 0)),  # MC (spans 3 columns)
            ('SPAN', (8, 0), (10, 0)),  # RC (spans 3 columns)
            ('SPAN', (11, 0), (11, 1)),  # Total
            ('SPAN', (12, 0), (12, 1)),  # Challan No
            ('SPAN', (13, 0), (13, 1)),  # Received Lock No
            ('SPAN', (14, 0), (14, 1)),  # Send Lock No
            ('SPAN', (15, 0), (15, 1)),  # Outlet Seal No
            ('SPAN', (16, 0), (16, 1)),  # Remarks

            # Data rows styling
            ('FONTNAME', (0, 2), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 2), (-1, -1), 8),
            ('ALIGN', (2, 2), (11, -1), 'RIGHT'),
            ('ALIGN', (0, 2), (0, -1), 'LEFT'),

            # IN TIME-OUT TIME column - smaller font size
            ('FONTSIZE', (1, 2), (1, -2), 7),

            # Challan No column - smaller font size and word wrap
            ('FONTSIZE', (12, 2), (12, -2), 6.5),
            ('ALIGN', (12, 2), (12, -2), 'LEFT'),

            # Lock number columns - smaller font size for better fit
            ('FONTSIZE', (13, 2), (15, -2), 6.5),
            ('ALIGN', (13, 2), (15, -2), 'CENTER'),

            # Add padding to prevent text from touching borders
            ('LEFTPADDING', (0, 0), (-1, -1), 2),
            ('RIGHTPADDING', (0, 0), (-1, -1), 2),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),

            # Total row styling
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ])

        table.setStyle(table_style)
        elements.append(table)

        # Add signature section
        elements.append(Spacer(1, 0.3 * inch))

        signature_style = ParagraphStyle(
            'Signature',
            parent=styles['Normal'],
            fontSize=9,
            fontName='Helvetica'
        )

        elements.append(Paragraph('Signature of Driver:...............', signature_style))
        elements.append(Spacer(1, 0.1 * inch))
        elements.append(Paragraph('Date:.............', signature_style))
        elements.append(Spacer(1, 0.2 * inch))

        # Create signature table
        sig_data = [
            ['Chilling Centre:', '', '', '', '', 'Q.A.Department:'],
            ['Signature:............', '', '', '', '', 'Signature:............'],
            ['Designation:............', '', '', '', '', 'Designation:............'],
            ['Date:............', '', '', '', '', 'Date:............']
        ]

        sig_table = Table(sig_data, colWidths=[2 * inch, 0.5 * inch, 0.5 * inch, 0.5 * inch, 0.5 * inch, 2 * inch])
        sig_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))

        elements.append(sig_table)

        # Build PDF
        doc.build(elements)
        output.seek(0)

        # Create attachment
        filename = f'Dispatch_Challan_Summary_{trip.name}_{self.transfer_date}.pdf'

        attachment = self.env['ir.attachment'].create({
            'name': filename,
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