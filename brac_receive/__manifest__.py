# -*- coding: utf-8 -*-
{
    'name': 'Receive',
    'summary': 'Receive',
    'description': 'Receive',
    'version': '18.0.1.0.0',
    'category': 'Tools',
    'author': 'Mehedi Khan',
    'maintainer': 'Mehedi Khan',
    'license': 'OPL-1',
    'depends': ['base', 'comparative_statement'],
    'data': [
        'security/ir.model.access.csv',
        'security/ir.rule.xml',
        'views/res_stock_picking_views.xml',
        # 'reports/report_header.xml',
    ],
    'installable': True,
    'application': True,
}
