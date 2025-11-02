import io
import base64
import xlsxwriter
import calendar
from datetime import datetime, timedelta

from odoo import models, fields, api, _


class StockPendingReportWizard(models.TransientModel):
    _name = 'day.book.purchase.report.wizard'
    _description = 'Day Book Purchase Report Wizard'

    start_date = fields.Date(string="Start Date")
    end_date = fields.Date(string="End Date")
    purchase_ids = fields.Many2many('purchase.order', sting='Purchase Order')

    def get_report_data(self):
        self.ensure_one()
        domain = []
        if not self.purchase_ids:
            raise ValueError(_("Please select at least one purchase order reference."))
        if self.start_date:
            domain.append(('date_order', '>=', self.start_date))
        if self.end_date:
            domain.append(('date_order', '<=', self.end_date))
        if self.purchase_ids:
            domain.append(('id', 'in', self.purchase_ids.ids))
        return self.env['purchase.order'].search(domain)

    def print_xl(self):
        """Generate the XLSX report and return it."""
        data = {'purchase_orders': self.get_report_data()}
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Day Book Purchase Report')

        self.generate_xlsx_report(data, sheet, workbook)
        workbook.close()
        output.seek(0)

        attachment_id = self.env['ir.attachment'].create({
            'name': f"Day_Book_Purchase_Report_{fields.Date.today()}.xlsx",
            'datas': base64.encodebytes(output.getvalue())
        })

        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment_id.id}",
            "target": "download",
        }

    @staticmethod
    def generate_xlsx_report(data, sheet, workbook):
        # Formats
        header_format = workbook.add_format({'align': 'center', 'bold': True, 'bg_color': '#FFFF99', 'border': 1})
        header_title = workbook.add_format(
            {'align': 'center', 'bold': True, 'bg_color': '#228B22', 'border': 1, 'font_color': 'white'})
        text_format = workbook.add_format({'border': 1, 'valign': 'vcenter', 'text_wrap': True})
        num_format = workbook.add_format({'border': 1, 'valign': 'vcenter', 'num_format': '#,##0.00'})

        # Header Row
        headers = [
            "Store", "ReceiptDate", "DC No", "DC Date", "Supp Inv No", "Supp Inv Date", "Product",
            "Description Of Item", "QtyReceived", "UnitPrice", "Unit", "Name Of The Firm",
            "PO No", "PO DATE", "PO Status", "PO Qty", "Qty Received", "Pending Qty",
            "Qty Accepted", "Qty Rejected", "Shipment No", "GRN DATE", "Amount",
            "Invoice No", "Invoice Date", "Invoice amount"
        ]

        # Title
        sheet.merge_range(0, 0, 0, len(headers) - 1, 'Day Book Purchase Report', header_title)

        # Column Headers
        for col, header in enumerate(headers):
            sheet.write(1, col, header, header_format)
            sheet.set_column(col, col, 15)

        row = 2

        for po in data['purchase_orders']:
            for line in po.order_line:
                # Fetch related stock pickings (GRNs)
                pickings = po.picking_ids.filtered(lambda p: p.state == 'done')
                picking = pickings[:1] if pickings else False

                # Fetch related vendor bills
                bills = po.invoice_ids.filtered(lambda inv: inv.state == 'posted')
                bill = bills[:1] if bills else False

                sheet.write(row, 0, line.product_id.store_type or '', text_format)  # Store
                sheet.write(row, 1, picking.date_done.strftime('%d-%m-%Y') if picking else '', text_format)  # ReceiptDate
                sheet.write(row, 2, picking.name if picking else '', text_format)  # DC No
                sheet.write(row, 3, picking.scheduled_date.strftime('%d-%m-%Y') if picking else '', text_format)  # DC Date
                sheet.write(row, 4, bill.name if bill else '', text_format)  # Supp Inv No
                sheet.write(row, 5, bill.invoice_date.strftime('%d-%m-%Y') if bill and bill.invoice_date else '', text_format)  # Supp Inv Date
                sheet.write(row, 6, line.product_id.default_code or '', text_format)  # Product
                sheet.write(row, 7, line.name or '', text_format)  # Description Of Item
                sheet.write(row, 8, line.product_qty, num_format)  # QtyReceived
                sheet.write(row, 9, line.price_unit, num_format)  # UnitPrice
                sheet.write(row, 10, line.product_uom.name, text_format)  # Unit
                sheet.write(row, 11, po.partner_id.name, text_format)  # Name Of The Firm
                sheet.write(row, 12, po.name, text_format)  # PO No
                sheet.write(row, 13, po.date_order.strftime('%d-%m-%Y') if po.date_order else '', text_format)  # PO DATE
                sheet.write(row, 14, po.state, text_format)  # PO Status
                sheet.write(row, 15, line.product_qty, num_format)  # PO Qty
                sheet.write(row, 16, line.qty_received, num_format)  # Qty Received
                sheet.write(row, 17, line.product_qty - line.qty_received, num_format)  # Pending Qty
                sheet.write(row, 18, line.qty_received, num_format)  # Qty Accepted
                sheet.write(row, 19, 0, num_format)  # Qty Rejected (custom)
                sheet.write(row, 20, picking.origin if picking else '', text_format)  # Shipment No
                sheet.write(row, 21, picking.date_done.strftime('%d-%m-%Y') if picking else '', text_format)  # GRN DATE
                sheet.write(row, 22, line.price_subtotal, num_format)  # Amount
                sheet.write(row, 23, bill.name if bill else '', text_format)  # Invoice No
                sheet.write(row, 24, bill.invoice_date.strftime('%d-%m-%Y') if bill and bill.invoice_date else '', text_format)  # Invoice Date
                sheet.write(row, 25, bill.amount_total if bill else 0.0, num_format)  # Invoice amount

                row += 1
