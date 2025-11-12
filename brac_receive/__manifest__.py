# -*- coding: utf-8 -*-
{
    'name': 'Receive',
    'summary': 'Receive',
    'description': 'Receive',
    'version': '18.0.1.2.11',
    'category': 'Tools',
    'author': 'Mehedi Khan',
    'maintainer': 'Mehedi Khan',
    'license': 'OPL-1',
    'depends': ['base', 'quality_control', 'comparative_statement', 'brac_dairy_report_header','brac_procurement'],
    'data': [
        'security/access_group.xml',
        'security/ir.model.access.csv',
        'security/ir.rule.xml',

        'views/res_stock_picking_views.xml',
        'views/res_quality_control.xml',
        'views/vendor_criteria_rating_view.xml',
        'views/res_account_move_view.xml',
        'views/quality_check_inherite_view.xml',

        'wizard/day_book_purchase_report_wizard_view.xml',

        'reports/qc_report_action.xml',
        'reports/qc_report_template.xml',

        'reports/grn_report_action.xml',
        'reports/grn_report_template.xml',
    ],
    'installable': True,
    'application': True,
}
