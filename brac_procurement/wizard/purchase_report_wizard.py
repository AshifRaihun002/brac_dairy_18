# -*- coding: utf-8 -*-
import io
import base64
import xlsxwriter
from collections import defaultdict
from datetime import datetime

from odoo import models, fields, api, _


class PurchaseOrderReportWizard(models.TransientModel):
    _name = 'purchase.order.report.wizard'
    _description = 'Purchase Order Report Wizard'

    start_date = fields.Date(string="Start Date", required=True)
    end_date = fields.Date(string="End Date", required=True)
    report_type = fields.Selection([
        ('supply_wise', 'Supply wise'),
        ('item_wise', 'Item Wise'),
        ('pm_wise', 'Procurement Method Wise'),
        ('requisition_wise', 'Requisition Wise'),
        ('category_wise', 'Category Wise'),
        ('po', 'Purchase Order')
    ], string='Report Type')
    vendor_ids = fields.Many2many('res.partner', string="Vendor", domain="[('is_vendor', '=', True)]")
    product_ids = fields.Many2many('product.product', string="Product")
    procurement_method = fields.Selection([
        ('quotation_method', 'Quotation Method'),
        ('framework_purchase', 'Framework Purchase'),
        ('direct_purchase', 'Direct Purchase'),
        ('ltm', 'LTM'),
        ('dp-ss', 'DP-SS'),
        ('otm', 'OTM'),
    ], string='Procurement Method')
    req_ids = fields.Many2many('brac.purchase.requisition', string="Purchase Requisitions")
    category_ids = fields.Many2many('product.category', string='Category')
    po_ids = fields.Many2many('purchase.order', string='Purchase Order')
    purchase_type = fields.Selection(
        [
            ('local', 'Local Purchase'),
            ('central', 'HO'),
            ('factory', 'Factory')
        ], string='Purchase Type', default='central'
    )
    company_id = fields.Many2many('res.company', string='Company', default=lambda self: self.env.company)

    @staticmethod
    def check_tuple_value_for_query(value_list: list):
        """This method take single list value and return tuple value after process
        when select more than one vendor, It will return string value when select one vendor.
        :Example:
        >> (13,14)
        >> '(13)'
        """
        if len(value_list) == 1:
            return f'({value_list[0].id})'
        return tuple([value.id for value in value_list])

    def get_report_query_data(self):
        """This method return purchase register listdict values based on raw query."""
        self.ensure_one()

        # Define the SQL query with placeholders for filters
        sql_query = f"""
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
                uom.name -> 'en_US' product_uom,
                pol.product_qty AS product_qty,
                pol.price_unit AS unit_price,
                pol.price_subtotal AS subtotal,
                po.date_planned AS delivery_date,
                hr.name AS company_person_name,
                pc.name AS category_name,
                po.state AS state,
                po.purchase_type AS purchase_type                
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
            WHERE
                    po.state != 'cancel'
                AND po.date_order BETWEEN %s AND %s
        """

        # Initialize filter parameters
        params = [self.start_date.strftime('%Y-%m-%d'), self.end_date.strftime('%Y-%m-%d')]

        # Apply additional filters only if provided
        if self.vendor_ids:
            sql_query += f" AND po.partner_id IN {self.check_tuple_value_for_query(self.vendor_ids)}"

        if self.product_ids:
            sql_query += f" AND pol.product_id IN {self.check_tuple_value_for_query(self.product_ids)}"

        if self.procurement_method:
            sql_query += f" AND po.procurement_method = '{self.procurement_method}'"

        if self.req_ids:
            sql_query += f" AND req.id IN {self.check_tuple_value_for_query(self.req_ids)}"

        if self.category_ids:
            sql_query += f" AND pc.id IN {self.check_tuple_value_for_query(self.category_ids)}"

        if self.po_ids:
            sql_query += f" AND po.id IN {self.check_tuple_value_for_query(self.po_ids)}"

        if self.purchase_type:
            sql_query += f" AND po.purchase_type = '{self.purchase_type}'"

        # Execute the SQL query
        self.env.cr.execute(sql_query, tuple(params))
        result = self.env.cr.dictfetchall()

        # If no results found and only date range is provided, ensure proper handling
        if not result:
            return []  # Return an empty list or appropriate value if no results found

        return result

    @staticmethod
    def prepare_report_dict_data(query_row_data: dict, report_data: list):
        """A function used for prepare data for pdf report table columns,
        It's take two args  `query_row_data` and `report_data`.

        :param dict query_row_data: dictionary holding query row dict data
        :param list report_data: List keep/append in columns value for report
        """
        report_data.append(
            {
                'project_name': query_row_data['project_name'],
                'req_name': query_row_data['req_name'],
                'req_date': query_row_data['req_date'],
                'po_issue_date': query_row_data['po_issue_date'],
                'po_name': query_row_data['po_name'],
                'name_of_method': query_row_data['name_of_method'],
                'purchase_type': query_row_data['purchase_type'],
                'lot_number': query_row_data['lot_number'],
                'vendor_name': query_row_data['vendor_name'],
                'product_name': query_row_data['product_name'],
                'product_uom': query_row_data['product_uom'],
                'product_qty': query_row_data['product_qty'],
                'unit_price': query_row_data['unit_price'],
                'subtotal': query_row_data['subtotal'],
                'delivery_date': query_row_data['delivery_date'],
                'company_person_name': query_row_data['company_person_name'],
                'category_name': query_row_data['category_name'],
                'state': query_row_data['state'],
            }
        )

    def process_pdf_report(self):
        """This function used for process query data and send to pdf report."""

        # Get the report data from get_report_query_data method
        query_row_data = self.get_report_query_data()

        # Prepare filter data with default values
        filter_info = {
            'start_date': self.start_date if self.start_date else '',
            'end_date': self.end_date if self.end_date else '',
        }
        if self.vendor_ids:
            vendor_name = [vendor_id.name for vendor_id in self.vendor_ids] if self.vendor_ids else 'All'
            filter_info.update({'vendor_name': vendor_name})

        if self.product_ids:
            product_name = [product_id.name for product_id in self.product_ids] if self.product_ids else 'All'
            filter_info.update({'product_name': product_name})

        if self.procurement_method:
            filter_info.update({'procurement_method': self.procurement_method})

        if self.req_ids:
            req_name = [req_id.name for req_id in self.req_ids] if self.req_ids else 'All'
            filter_info.update({'req_name': req_name})

        if self.category_ids:
            category_name = [category_id.name for category_id in self.category_ids] if self.category_ids else 'All'
            filter_info.update({'category_name': category_name})

        # Prepare the data for the report pass the data based on filter data to template
        report_dict = {}

        for vendor in filter_info.get('vendor_name', []):
            report_dict.update({f'{vendor}': []})

        for product in filter_info.get('product_name', []):
            report_dict.update({f'{product}': []})

        if filter_info.get('procurement_method'):
            report_dict.update({'procurement_method': []})

        for req_value in filter_info.get('req_name', []):
            report_dict.update({f'{req_value}': []})

        for category_value in filter_info.get('category_name', []):
            report_dict.update({f'{category_value}': []})

        # process and store query row data in report_dict variable
        for line in query_row_data:
            # If vendor is present, categorize by vendor
            if self.vendor_ids:
                report_data = report_dict.get(line['vendor_name'], [])

            # Otherwise, if procurement method exists, categorize by method
            elif filter_info.get('procurement_method'):
                report_data = report_dict.get('procurement_method', [])

            # Similarly, check for requisition and category
            elif self.req_ids:
                report_data = report_dict.get(line['req_name'], [])
            elif self.category_ids:
                report_data = report_dict.get(line['category_name'], [])
            elif self.product_ids:
                product_name = line['product_name'].split(']')
                if len(product_name) > 1:
                    product_name = product_name[1].strip()
                report_data = report_dict.get(product_name[0], [])
            else:
                if not report_dict.get('all_data'):
                    report_dict.update({'all_data': []})

                # Default case for when only date range is selected

                report_data = report_dict.get('all_data', [])

            self.prepare_report_dict_data(line, report_data)

        # context_data for pdf report
        context_data = {
            'vendor_data': report_dict,  # 'docs' is used in Odoo report templates
            'filter_data': filter_info,  # filter information for the report
            'name': self._description
        }

        # Return the report action, passing the data dictionary to the template
        return self.env.ref('brac_procurement.action_purchase_order_report').report_action(self, data=context_data)

    def print_xl(self):
        """This function used for process query data and send to xlsx report."""
        data = {'products': self.get_report_query_data()}

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        # Add Work Sheet with name
        sheet = workbook.add_worksheet('Purchase Order Report')

        # Prepare XLSX sheet
        self.generate_xlsx_report(data, sheet, workbook)
        workbook.close()
        output.seek(0)

        attachment_id = self.env['ir.attachment'].sudo().create({
            'name': f"Purchase Order Report - {_('XLSX report')}",
            'datas': base64.encodebytes(output.getvalue())
        })
        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment_id.id}",
            "target": "download",
        }

    @staticmethod
    def generate_xlsx_report(data, sheet, workbook):
        # Define cell formats
        header_format = workbook.add_format({
            'valign': 'vcenter', 'align': 'center', 'bold': True, 'bg_color': '#FFFF99', 'border': 1
        })
        header_format_title = workbook.add_format({'align': 'center', 'bold': True, 'bg_color': '#228B22', 'border': 1})
        total_format = workbook.add_format({'bold': True, 'border': 1, 'bg_color': '#D9EAD3'})
        text_format = workbook.add_format({
            'border': 1, 'valign': 'vcenter', 'indent': 1
        })
        number_format = workbook.add_format({'border': 1, 'valign': 'vcenter', 'text_wrap': True, 'indent': 1})

        # Write headers
        headers = [
            'Project Name', 'Requisition ID', 'Requisition Name', 'Requisition Date', 'PO Name',
            'Procurement Method', 'Lot Number', 'PO Issue Date', 'Vendor Name', 'Product Name', 'Product UOM',
            'Product Quantity', 'Unit Price', 'Subtotal', 'Delivery Date', 'Company Person Name',
            'Category Name', 'State'
        ]

        sheet.merge_range(0, 0, 0, 26, 'BRAC AI Enterise Purchase Regester Report', header_format_title)

        # Set column widths for better spacing
        for index, header in enumerate(headers):
            sheet.set_column(index, index, len(header) + 5)

        for col, header in enumerate(headers):
            sheet.write(1, col, header, header_format)

        # Write data rows
        for row, record in enumerate(data['products'], start=2):
            sheet.write(row, 0, record['project_name'], text_format)
            sheet.write(row, 1, record['req_id'], text_format)
            sheet.write(row, 2, record['req_name'], text_format)
            sheet.write(row, 3, str(record['req_date']), text_format)
            sheet.write(row, 4, record['po_name'], text_format)
            sheet.write(row, 5, record['name_of_method'], text_format)
            sheet.write(row, 5, record['purchase_type'], text_format)
            sheet.write(row, 6, record['lot_number'], text_format)
            sheet.write(row, 7, str(record['po_issue_date']), text_format)
            sheet.write(row, 8, record['vendor_name'], text_format)
            sheet.write(row, 9, record['product_name'], text_format)
            sheet.write(row, 10, record['product_uom'], text_format)
            sheet.write(row, 11, record['product_qty'], number_format)
            sheet.write(row, 12, record['unit_price'], number_format)
            sheet.write(row, 13, record['subtotal'], number_format)
            sheet.write(row, 14, str(record['delivery_date']), text_format)
            sheet.write(row, 15, record['company_person_name'], text_format)
            sheet.write(row, 16, record['category_name'], text_format)
            sheet.write(row, 17, record['state'], text_format)

        total_row = len(data['products']) + 2  # 2 header rows + data rows
        total_subtotal = sum(record['subtotal'] for record in data['products'])
        total_quantity = sum(record['product_qty'] for record in data['products'])

        # Write totals
        sheet.write(total_row, 10, 'TOTAL', total_format)  # Label cell (e.g., under 'Product UOM')
        sheet.write(total_row, 11, total_quantity, total_format)  # PO Quantity total
        sheet.write(total_row, 13, total_subtotal, total_format)  # Subtotal t

        # Close the workbook and prepare the binary data
        workbook.close()
