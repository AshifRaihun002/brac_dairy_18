# -*- coding: utf-8 -*-
{
    "name": "Generate Bill from GRN",
    "summary": "Generate Bill from GRN with Selected Receipt items.",
    "description": """Generate Bill from GRN with Selected Receipt items.""",
    "author": "Mehedi Khan",
    "website": "https://www.misl.com",
    "category": "invoice",
    "version": "18.0.1.0.0",
    "depends": ['base', 'purchase', 'stock', 'purchase_stock', 'accountant', 'brac_dairy_report_header'],
    "data": [
        "security/pasha_po_invoice_access_group.xml",
        "security/ir.model.access.csv",

        "data/stock_picking_create_invoice_action.xml",

        "views/res_stock_picking.xml",

        "reports/qc_report_template.xml",
        "reports/qc_report_action.xml",
    ],
    "license": "LGPL-3",
}
