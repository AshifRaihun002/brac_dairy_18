# -*- coding: utf-8 -*-
{
    'name': 'Indent Process for Product Transfer',
    'summary': 'Indent Process for Product Transfer',
    'description': 'Indent Process for Product Transfer from store to store other wise do Purchase Order by PR',
    'version': '18.0.1.2.4',
    'category': 'Purchase',
    'author': 'Mehedi Khan',
    'maintainer': 'Mehedi Khan',
    'license': 'OPL-1',
    'depends': ['base', 'mail', 'nm_approval', 'product', 'hr', 'stock', 'brac_procurement'],
    'data': [
        'data/index_process_seq.xml',

        'security/ir.model.access.csv',
        'security/multi_company_rules.xml',

        'views/indent_process_view.xml',
        'views/res_stock_picking_view.xml',
        'views/res_stock_move_view.xml',
        'views/res_purchase_requisition_view.xml',
        'views/indent_transit_location_conf.xml',

        'reports/indent_material_report_action.xml',
        'reports/indent_material_report_template.xml',
    ],
    'installable': True,
    'application': True,
}
