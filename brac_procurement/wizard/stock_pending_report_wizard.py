import io
import base64
import xlsxwriter
import calendar
from datetime import datetime, timedelta

from odoo import models, fields, api, _


class StockPendingReportWizard(models.TransientModel):
    _name = 'stock.pending.report.wizard'
    _description = 'Stock Pending Report Wizard'

    start_date = fields.Date(string="Start Date", required=True)
    end_date = fields.Date(string="End Date", required=True)
    purchase_type = fields.Selection(
        [
            ('local', 'BS Own Purchase'),
            ('central', 'Via Supply Chain')
        ],
        string='Purchase Type',
        default='central',
    )

    def get_report_query_data(self):
        """Return purchase order report data based on SQL query with the selected date range."""
        # SQL Query
        sql_query = """
        SELECT
        company.name AS project_name,
        req.id AS req_id,
        req.name AS req_name,
        req.create_date AS req_date,
        po.name AS po_name,
        po.procurement_method AS name_of_method,
        rfq_line.lot_number AS lot_number,
        po.create_date AS po_issue_date,
        vendor.name AS vendor_name,
        pt.name -> 'en_US' AS product_name,
        uom.name -> 'en_US' AS product_uom,
        pol.product_qty AS product_qty,
        pol.price_unit AS unit_price,
        pol.price_subtotal AS subtotal,
        po.date_planned AS delivery_date,
        hr.name AS company_person_name,
        pc.name AS category_name,
        po.state AS state,
        po.receipt_status,
        po.purchase_type AS purchase_type,
        
        -- Calculate received quantity from stock_move based on whether backorder exists
        COALESCE(received_data.received_qty, 0) AS received_qty,
        
        -- Calculate pending quantity based on backorder status and received quantity
        CASE 
            WHEN COALESCE(received_data.received_qty, 0) < pol.product_qty
                AND EXISTS (
                    SELECT 1
                    FROM stock_move sm
                    JOIN stock_picking sp ON sp.id = sm.picking_id
                    WHERE sm.purchase_line_id = pol.id
                      AND sm.state NOT IN ('done', 'cancel')
                )
            THEN pol.product_qty - COALESCE(received_data.received_qty, 0)
            ELSE 0
        END AS pending_qty,
    
        -- Delivery Schedule Fields
        ds.assign_person AS delivery_assign_person_id,  -- Keep the ID for reference
        emp.name AS delivery_assign_person_name,  -- Get the name of the assigned person
        ds.quantity AS delivery_quantity,
        ds.date AS receive_date,
        sw.name AS delivery_location,
    
        -- Last Approval History Fields
        last_approval.last_approval_date,
        approver.id AS approval_user_id,  -- Store ID for reference
        approver.login AS approval_user_name  -- Adjust this based on your schema
    
    FROM
        purchase_order po
    LEFT JOIN
        purchase_order_line pol ON po.id = pol.order_id
    LEFT JOIN
        brac_purchase_requisition req ON pol.requisition_id = req.id
    LEFT JOIN
        request_for_quotation_line rfq_line ON pol.lot_id = rfq_line.id
    LEFT JOIN
        res_partner vendor ON po.partner_id = vendor.id
    LEFT JOIN 
        res_company company ON po.company_id = company.id
    LEFT JOIN
        uom_uom uom ON pol.product_uom = uom.id
    LEFT JOIN
        hr_employee hr ON po.company_person_id = hr.id
    LEFT JOIN
        product_product pp ON pol.product_id = pp.id
    LEFT JOIN 
        product_template pt ON pp.product_tmpl_id = pt.id
    LEFT JOIN
        product_category pc ON pt.categ_id = pc.id
    
    -- Subquery to get the total received quantity for each purchase order line
    LEFT JOIN (
        SELECT 
            sm.purchase_line_id AS line_id,
            SUM(sm.quantity) AS received_qty  -- Using quantity_done for actual received quantity
        FROM 
            stock_move sm
        JOIN 
            stock_picking sp ON sp.id = sm.picking_id
        WHERE 
            sm.state = 'done'
        GROUP BY 
            sm.purchase_line_id
    ) AS received_data ON received_data.line_id = pol.id
    
    -- Join with Purchase Delivery Schedule
    LEFT JOIN purchase_delivery_schedule ds ON ds.purchase_order_line = pol.id
    LEFT JOIN stock_warehouse sw ON ds.delivery_place = sw.id
    
    -- Join to get the employee name based on the assign_person
    LEFT JOIN hr_employee emp ON ds.assign_person = emp.id  -- Join to get the employee name
    
    -- Subquery to get the latest approval history entry
    LEFT JOIN (
        SELECT DISTINCT ON (ah.po_id)
            ah.po_id,
            ah.date AS last_approval_date,
            ah.user_id
        FROM 
            po_approval_history ah
        ORDER BY
            ah.po_id, ah.date DESC
    ) AS last_approval ON last_approval.po_id = po.id
    LEFT JOIN res_users AS approver ON last_approval.user_id = approver.id
    
    WHERE
        po.state != 'cancel'
            AND po.date_order BETWEEN %s AND %s
            AND po.receipt_status != 'full'
        """

        # Execute SQL query with date parameters
        params = [self.start_date, self.end_date]
        if self.purchase_type:
            sql_query += f" AND po.purchase_type = '{self.purchase_type}'"
        self.env.cr.execute(sql_query, params)
        return self.env.cr.dictfetchall()


    def print_xl(self):
        """Generate the XLSX report and return it."""
        data = {'products': self.get_report_query_data()}
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        # Add Work Sheet with name
        sheet = workbook.add_worksheet('Stock pending Report')

        self.generate_xlsx_report(data, sheet, workbook)
        workbook.close()
        output.seek(0)
        output.read()
        attachment_id = self.env['ir.attachment'].create({
            'name': f"Stock Pending Report- {_('XLSX report')}",
            'datas': base64.encodebytes(output.getvalue())
        })

        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment_id.id}",
            "target": "download",
        }

    @staticmethod
    def generate_xlsx_report(data, sheet, workbook):
        # Define formats
        header_format = workbook.add_format({'align': 'center', 'bold': True, 'bg_color': '#FFFF99', 'border': 1})
        header_format_title = workbook.add_format({'align': 'center', 'bold': True, 'bg_color': '#228B22', 'border': 1})
        text_format = workbook.add_format({'border': 1, 'valign': 'vcenter', 'text_wrap': True})
        number_format = workbook.add_format({'border': 1, 'valign': 'vcenter'})
        total_format = workbook.add_format({'bold': True, 'border': 1, 'bg_color': '#D9EAD3'})

        # Headers
        headers = [
            'Project Name', 'Requisition ID', 'Requisition Name', 'Requisition Date', 'PO Name',
            'Procurement Method','Purchase Type', 'Lot Number', 'PO Issue Date', 'Vendor Name', 'Product Name',
            'Product UOM', 'PO Quantity', 'Unit Price', 'Subtotal', 'Delivery Date',
            'Company Person Name', 'Category Name', 'State','Assigned Person Name','Delivery Quantity Based On Schedule','Receiving Date Based On Schedule',
            'Delivery Location','Final Approve Date','Final Approver Name', 'Received Qty', 'Pending Qty','Receipt Status'
        ]

        # Write header
        sheet.merge_range(0, 0, 0, len(headers), 'BRAC AI Enterise Srock Pending Report', header_format_title)

        for col, header in enumerate(headers):
            sheet.write(1, col, header, header_format)
            sheet.set_column(col, col, len(header) + 5)  # Adjust column width

        # Write data rows
        for row, record in enumerate(data['products'], start=2):
            sheet.set_row(row, 29)
            sheet.write(row, 0, record['project_name'], text_format)
            sheet.write(row, 1, record['req_id'], text_format)
            sheet.write(row, 2, record['req_name'], text_format)
            sheet.write(row, 3, str(record['req_date']), text_format)
            sheet.write(row, 4, record['po_name'], text_format)
            sheet.write(row, 5, record['name_of_method'], text_format)
            sheet.write(row, 6, record['purchase_type'], text_format)
            sheet.write(row, 7, record['lot_number'], text_format)
            sheet.write(row, 8, str(record['po_issue_date']), text_format)
            sheet.write(row, 9, record['vendor_name'], text_format)
            sheet.write(row, 10, record['product_name'], text_format)
            sheet.write(row, 11, record['product_uom'], text_format)
            sheet.write(row, 12, record['product_qty'], number_format)
            sheet.write(row, 13, record['unit_price'], number_format)
            sheet.write(row, 14, record['subtotal'], number_format)
            sheet.write(row, 15, str(record['delivery_date']), text_format)
            sheet.write(row, 16, record['company_person_name'], text_format)
            sheet.write(row, 17, record['category_name'], text_format)
            sheet.write(row, 18, record['state'], text_format)
            sheet.write(row, 19, record['delivery_assign_person_name'],text_format)
            sheet.write(row, 20, record['delivery_quantity'], number_format)
            sheet.write(row, 21, str(record['receive_date']), text_format)
            sheet.write(row, 22, record['delivery_location'], text_format)
            sheet.write(row, 23, str(record['last_approval_date']), text_format)
            sheet.write(row, 24, record['approval_user_name'], text_format)
            sheet.write(row, 25, record['received_qty'], number_format)
            sheet.write(row, 26, record['pending_qty'], number_format)
            sheet.write(row, 27, record['receipt_status'], text_format)
        total_row = len(data['products']) + 2  # 2 header rows + data rows
        total_subtotal = sum(record['subtotal'] for record in data['products'])
        total_quantity = sum(record['product_qty'] for record in data['products'])

        # Write totals
        sheet.write(total_row, 10, 'TOTAL', total_format)  # Label cell (e.g., under 'Product UOM')
        sheet.write(total_row, 12, total_quantity, total_format)  # PO Quantity total
        sheet.write(total_row, 14, total_subtotal, total_format)  # Subtotal t

