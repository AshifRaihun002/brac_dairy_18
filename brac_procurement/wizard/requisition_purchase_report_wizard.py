import io
import base64
import xlsxwriter

from odoo import models, fields, api, _


class RequisitionPurchaseReportWizard(models.TransientModel):
    _name = 'requisition.purchase.wizard'
    _description = 'Requisition Purchase Report Wizard'

    start_date = fields.Date(string="Start Date")
    end_date = fields.Date(string="End Date")
    requisition_ids = fields.Many2many('brac.purchase.requisition', string='Purchase Requisition')
    product_ids = fields.Many2many('product.product', string='Product')
    category_ids = fields.Many2many('product.category', string='Product Category')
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
        """Fetch requisitions with applied filters."""
        self.ensure_one()
        domain = []
        if self.start_date and self.end_date:
            domain += [('requisition_date', '>=', self.start_date), ('requisition_date', '<=', self.end_date)]
        if self.requisition_ids:
            domain.append(('id', 'in', self.requisition_ids.ids))
        if self.store_type:
            domain.append(('store_type', '=', self.store_type))
        if self.category_ids:
            domain.append(('line_ids.product_id.categ_id', 'in', self.category_ids.ids))
        if self.product_ids:
            domain.append(('line_ids.product_id', 'in', self.product_ids.ids))
        return self.env['brac.purchase.requisition'].sudo().search(domain)

    def print_xl(self):
        """Generate the XLSX report and return it."""
        data = self.get_report_data()
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Requisition Purchase Report')

        self.generate_xlsx_report(data, sheet, workbook)
        workbook.close()
        output.seek(0)

        attachment_id = self.env['ir.attachment'].sudo().create({
            'name': f"Requisition_Purchase_Report_{fields.Date.today()}.xlsx",
            'datas': base64.encodebytes(output.getvalue())
        })

        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment_id.id}",
            "target": "download",
        }

    @staticmethod
    def generate_xlsx_report(datas, sheet, workbook):
        """Create XLSX structure for requisition and purchase comparison."""

        # === FORMATS ===
        title_fmt = workbook.add_format({
            'align': 'center', 'bold': True, 'bg_color': '#006400',
            'font_color': 'white', 'font_size': 14, 'border': 1
        })
        header_fmt = workbook.add_format({
            'align': 'center', 'bold': True, 'bg_color': '#FFFF99', 'border': 1
        })
        text_fmt = workbook.add_format({'border': 1, 'valign': 'vcenter', 'text_wrap': True})
        num_fmt = workbook.add_format({'border': 1, 'valign': 'vcenter', 'num_format': '#,##0.00'})

        # === TITLE ===
        sheet.merge_range('A1:K1', 'Purchase Requisition vs Purchase Order Report', title_fmt)
        sheet.set_row(0, 30)

        # === COLUMN HEADERS ===
        headers = [
            "Requisition No", "Date", "Store Type", "Product", "Category",
            "Requisition Qty", "Budget Unit Price", "Budget Subtotal",
            "PO Qty", "PO Unit Price", "PO Subtotal", "Saving"
        ]
        sheet.write_row('A3', headers, header_fmt)
        col_widths = [20, 15, 20, 30, 20, 12, 15, 15, 12, 15, 15, 15]
        for idx, width in enumerate(col_widths):
            sheet.set_column(idx, idx, width)

        # === DATA FILL ===
        row = 3
        total_req_subtotal = total_po_subtotal = total_saving = 0.0

        for req in datas:
            for line in req.line_ids:
                po_lines = line.purchase_order_line_ids.filtered(lambda pl: pl.order_id.state not in ['cancel'])

                req_qty = line.product_uom_qty or 0.0
                req_price = line.price_unit or 0.0
                req_subtotal = req_qty * req_price

                po_qty = sum(po_lines.mapped('product_qty')) or 0.0
                po_price = (sum(po_lines.mapped('price_unit')) / len(po_lines)) if po_lines else 0.0
                po_subtotal = sum(po_lines.mapped(lambda l: l.product_qty * l.price_unit)) or 0.0

                # ✅ Saving = Purchased Qty * (Requisition Unit Price - PO Unit Price)
                saving = po_qty * (req_price - po_price)

                total_req_subtotal += req_subtotal
                total_po_subtotal += po_subtotal
                total_saving += saving

                sheet.write(row, 0, req.name or '', text_fmt)
                sheet.write(row, 1, str(req.requisition_date or ''), text_fmt)
                sheet.write(row, 2, dict(req._fields['store_type'].selection).get(req.store_type, ''), text_fmt)
                sheet.write(row, 3, line.product_id.display_name or '', text_fmt)
                sheet.write(row, 4, line.product_id.categ_id.display_name or '', text_fmt)
                sheet.write_number(row, 5, req_qty, num_fmt)
                sheet.write_number(row, 6, req_price, num_fmt)
                sheet.write_number(row, 7, req_subtotal, num_fmt)
                sheet.write_number(row, 8, po_qty, num_fmt)
                sheet.write_number(row, 9, po_price, num_fmt)
                sheet.write_number(row, 10, po_subtotal, num_fmt)
                sheet.write_number(row, 11, saving, num_fmt)

                row += 1

        # === TOTAL ROW ===
        total_fmt = workbook.add_format({'align': 'right', 'bold': True, 'bg_color': '#D9EAD3', 'border': 1})
        num_total_fmt = workbook.add_format({
            'align': 'right', 'bold': True, 'bg_color': '#D9EAD3',
            'border': 1, 'num_format': '#,##0.00'
        })

        sheet.write(row, 0, "TOTAL", total_fmt)
        for col in range(1, 7):
            sheet.write_blank(row, col, None, total_fmt)
        sheet.write_number(row, 7, total_req_subtotal, num_total_fmt)
        sheet.write_blank(row, 8, None, total_fmt)
        sheet.write_blank(row, 9, None, total_fmt)
        sheet.write_number(row, 10, total_po_subtotal, num_total_fmt)
        sheet.write_number(row, 11, total_saving, num_total_fmt)
