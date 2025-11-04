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
    vendor_ids = fields.Many2many('res.partner', sting='Supplier')
    product_ids = fields.Many2many('product.product', sting='Product')
    category_ids = fields.Many2many('product.category', sting='Product Category')
    procurement_method = fields.Selection(
        [
            ('quotation_method', 'Quotation Method'),
            ('framework_purchase', 'Framework Purchase'),
            ('direct_purchase', 'Direct Purchase'),
            ('ltm', 'LTM'),
            ('dp-ss', 'DP-SS'),
            ('otm', 'OTM'),
        ], string='Procurement Method'
    )
    store_type = fields.Selection(
        [
            ('store', "General Store"),
            ('spare_parts', "Spare Store"),
            ('ho', "Admin Store HO"),
            ('finish_goods', 'Finished Goods'),
            ('spare_store_workshop', 'Spare Sore / Automobile Workshop'),
        ], string='Store'
    )

    def get_report_data(self):
        self.ensure_one()
        domain = []
        if self.start_date and self.end_date:
            domain.extend([('date_order', '>=', self.start_date), ('date_order', '<=', self.end_date)])
        if self.purchase_ids:
            domain.append(('id', 'in', self.purchase_ids.ids))
        if self.vendor_ids:
            domain.append(('partner_id', 'in', self.vendor_ids.ids))
        if self.product_ids:
            domain.append(('order_line.product_id', 'in', self.product_ids.ids))
        if self.store_type:
            domain.append(('order_line.product_id.store_type', '=', self.store_type))
        if self.category_ids:
            domain.append(('order_line.product_id.categ_id', 'in', self.category_ids.ids))
        if self.procurement_method:
            domain.append(('procurement_method', '=', self.procurement_method))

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

        attachment_id = self.env['ir.attachment'].sudo().create({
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
                pickings = po.picking_ids.filtered(lambda p: p.state == 'done' and p.picking_type_code == 'incoming')
                bills = po.invoice_ids.filtered(lambda inv: inv.state == 'posted')

                # If there are both pickings and bills, show all combinations
                if pickings and bills:
                    for picking in pickings:
                        move_ids = picking.move_ids.filtered(
                            lambda r: r.product_id.id == line.product_id.id and r.state == 'done'
                        )
                        return_ids = picking.return_ids.filtered(lambda r: r.state == 'done').move_ids.filtered(
                            lambda r: r.product_id.id == line.product_id.id and r.state == 'done'
                        )

                        product_move_qty = sum(move_ids.mapped('quantity')) if move_ids else 0.0
                        product_return_qty = sum(return_ids.mapped('quantity')) if return_ids else 0.0
                        received_qty = product_move_qty - product_return_qty

                        pass_check_ids = picking.check_ids.filtered(
                            lambda r: r.quality_state == 'pass' and r.test_type == 'passfail' and r.product_id.id == line.product_id.id
                        )
                        pass_qty = sum(pass_check_ids.mapped('qty_line')) if pass_check_ids else 0.0
                        fail_check_ids = picking.check_ids.filtered(
                            lambda r: r.quality_state == 'fail' and r.test_type == 'passfail' and r.product_id.id == line.product_id.id
                        )
                        fail_qty = sum(fail_check_ids.mapped('qty_line')) if fail_check_ids else 0.0

                        for bill in bills:
                            sheet.write(row, 0, line.product_id.store_type.capitalize() or '', text_format)  # Store
                            sheet.write(row, 1, picking.date_done.strftime('%d-%m-%Y') if picking.date_done else '', text_format)  # ReceiptDate
                            sheet.write(row, 2, picking.dc_no or '', text_format)  # DC No
                            sheet.write(row, 3, picking.dc_date.strftime('%d-%m-%Y') if picking.dc_date else '', text_format)  # DC Date
                            sheet.write(row, 4, picking.invoice_number if picking.invoice_number else '', text_format) # Supp Inv No
                            sheet.write(row, 5, picking.invoice_date.strftime('%d-%m-%Y') if bill and picking.invoice_date else '', text_format) # Supp Inv Date
                            sheet.write(row, 6, line.product_id.name or '', text_format)  # Product
                            sheet.write(row, 7, line.name or '', text_format)  # Description Of Item
                            sheet.write(row, 8, line.qty_received, num_format)  # QtyReceived
                            sheet.write(row, 9, line.price_unit, num_format)  # UnitPrice
                            sheet.write(row, 10, line.product_uom.name or '', text_format)  # Unit
                            sheet.write(row, 11, po.partner_id.name or '', text_format)  # Name Of The Firm
                            sheet.write(row, 12, po.name, text_format)  # PO No
                            sheet.write(row, 13, po.date_order.strftime('%d-%m-%Y') if po.date_order else '', text_format)  # PO DATE
                            sheet.write(row, 14, po.state, text_format)  # PO Status
                            sheet.write(row, 15, line.product_qty, num_format)  # PO Qty
                            sheet.write(row, 16, received_qty, num_format)  # Qty Received
                            sheet.write(row, 17, line.product_qty - line.qty_received, num_format)  # Pending Qty
                            sheet.write(row, 18, pass_qty-product_return_qty, num_format)  # Qty Accepted
                            sheet.write(row, 19, fail_qty, num_format)  # Qty Rejected
                            sheet.write(row, 20, picking.name or '', text_format)  # Shipment No
                            sheet.write(row, 21, picking.date_done.strftime('%d-%m-%Y') if picking.date_done else '', text_format)  # GRN DATE
                            sheet.write(row, 22, line.price_subtotal, num_format)  # Amount
                            sheet.write(row, 23, bill.name, text_format)  # Invoice No
                            sheet.write(row, 24, bill.invoice_date.strftime('%d-%m-%Y') if bill.invoice_date else '', text_format)  # Invoice Date
                            sheet.write(row, 25, bill.amount_total, num_format)  # Invoice amount
                            row += 1

                # If only pickings (no bills)
                elif pickings:
                    for picking in pickings:
                        move_ids = picking.move_ids.filtered(
                            lambda r: r.product_id.id == line.product_id.id and r.state == 'done'
                        )
                        return_ids = picking.return_ids.filtered(lambda r: r.state == 'done').move_ids.filtered(
                            lambda r: r.product_id.id == line.product_id.id and r.state == 'done'
                        )

                        product_move_qty = sum(move_ids.mapped('quantity')) if move_ids else 0.0
                        product_return_qty = sum(return_ids.mapped('quantity')) if return_ids else 0.0
                        received_qty = product_move_qty - product_return_qty

                        pass_check_ids = picking.check_ids.filtered(lambda r: r.quality_state == 'pass' and r.test_type == 'passfail' and r.product_id.id == line.product_id.id)
                        pass_qty = sum(pass_check_ids.mapped('qty_line'))
                        fail_check_ids = picking.check_ids.filtered(lambda r: r.quality_state == 'fail' and r.test_type == 'passfail' and r.product_id.id == line.product_id.id)
                        fail_qty = sum(fail_check_ids.mapped('qty_line'))


                        sheet.write(row, 0, line.product_id.store_type.capitalize() or '', text_format)
                        sheet.write(row, 1, picking.date_done.strftime('%d-%m-%Y') if picking.date_done else '', text_format)
                        sheet.write(row, 2, picking.dc_no or '', text_format)
                        sheet.write(row, 3, picking.dc_date.strftime('%d-%m-%Y') if picking.dc_date else '', text_format)
                        sheet.write(row, 4, picking.invoice_number if picking.invoice_number else '', text_format)  # Supp Inv No
                        sheet.write(row, 5, picking.invoice_date.strftime('%d-%m-%Y') if picking.invoice_date else '', text_format)  # Supp Inv Date
                        sheet.write(row, 6, line.product_id.name or '', text_format)
                        sheet.write(row, 7, line.name or '', text_format)
                        sheet.write(row, 8, received_qty, num_format)
                        sheet.write(row, 9, line.price_unit, num_format)
                        sheet.write(row, 10, line.product_uom.name or '', text_format)
                        sheet.write(row, 11, po.partner_id.name or '', text_format)
                        sheet.write(row, 12, po.name, text_format)
                        sheet.write(row, 13, po.date_order.strftime('%d-%m-%Y') if po.date_order else '', text_format)
                        sheet.write(row, 14, po.state, text_format)
                        sheet.write(row, 15, line.product_qty, num_format)
                        sheet.write(row, 16, line.qty_received, num_format)
                        sheet.write(row, 17, line.product_qty - line.qty_received, num_format)
                        sheet.write(row, 18, pass_qty-product_return_qty, num_format)  # Qty Accepted
                        sheet.write(row, 19, fail_qty, num_format)  # Qty Rejected
                        sheet.write(row, 20, picking.name or '', text_format)
                        sheet.write(row, 21, picking.date_done.strftime('%d-%m-%Y') if picking.date_done else '', text_format)
                        sheet.write(row, 22, line.price_subtotal, num_format)
                        sheet.write(row, 23, '', text_format)
                        sheet.write(row, 24, '', text_format)
                        sheet.write(row, 25, 0.0, num_format)
                        row += 1

                # If only bills (no pickings)
                elif bills:
                    for bill in bills:
                        sheet.write(row, 0, line.product_id.store_type.capitalize() or '', text_format)
                        sheet.write(row, 1, '', text_format)
                        sheet.write(row, 2, '', text_format)
                        sheet.write(row, 3, '', text_format)
                        sheet.write(row, 4, '', text_format)
                        sheet.write(row, 5, '', text_format)
                        sheet.write(row, 6, line.product_id.name or '', text_format)
                        sheet.write(row, 7, line.name or '', text_format)
                        sheet.write(row, 8, '', num_format)
                        sheet.write(row, 9, line.price_unit, num_format)
                        sheet.write(row, 10, line.product_uom.name or '', text_format)
                        sheet.write(row, 11, po.partner_id.name or '', text_format)
                        sheet.write(row, 12, po.name, text_format)
                        sheet.write(row, 13, po.date_order.strftime('%d-%m-%Y') if po.date_order else '', text_format)
                        sheet.write(row, 14, po.state, text_format)
                        sheet.write(row, 15, line.product_qty, num_format)
                        sheet.write(row, 16, line.qty_received, num_format)
                        sheet.write(row, 17, line.product_qty - line.qty_received, num_format)
                        sheet.write(row, 18, 0, num_format)
                        sheet.write(row, 19, 0, num_format)
                        sheet.write(row, 20, '', text_format)
                        sheet.write(row, 21, '', text_format)
                        sheet.write(row, 22, line.price_subtotal, num_format)
                        sheet.write(row, 23, bill.name or '', text_format)
                        sheet.write(row, 24, bill.invoice_date.strftime('%d-%m-%Y') if bill.invoice_date else '', text_format)
                        sheet.write(row, 25, bill.amount_total or 0.0, num_format)
                        row += 1

                # If no pickings and no bills
                else:
                    sheet.write(row, 0, line.product_id.store_type.capitalize() or '', text_format)
                    sheet.write(row, 1, '', text_format)
                    sheet.write(row, 2, '', text_format)
                    sheet.write(row, 3, '', text_format)
                    sheet.write(row, 4, '', text_format)
                    sheet.write(row, 5, '', text_format)
                    sheet.write(row, 6, line.product_id.name or '', text_format)
                    sheet.write(row, 7, line.name or '', text_format)
                    sheet.write(row, 8, '', num_format)
                    sheet.write(row, 9, line.price_unit, num_format)
                    sheet.write(row, 10, line.product_uom.name or '', text_format)
                    sheet.write(row, 11, po.partner_id.name or '', text_format)
                    sheet.write(row, 12, po.name, text_format)
                    sheet.write(row, 13, po.date_order.strftime('%d-%m-%Y') if po.date_order else '', text_format)
                    sheet.write(row, 14, po.state, text_format)
                    sheet.write(row, 15, line.product_qty, num_format)
                    sheet.write(row, 16, line.qty_received, num_format)
                    sheet.write(row, 17, line.product_qty - line.qty_received, num_format)
                    sheet.write(row, 18, 0, num_format)
                    sheet.write(row, 19, 0, num_format)
                    sheet.write(row, 20, '', text_format)
                    sheet.write(row, 21, '', text_format)
                    sheet.write(row, 22, line.price_subtotal, num_format)
                    sheet.write(row, 23, '', text_format)
                    sheet.write(row, 24, '', text_format)
                    sheet.write(row, 25, 0.0, num_format)
                    row += 1
