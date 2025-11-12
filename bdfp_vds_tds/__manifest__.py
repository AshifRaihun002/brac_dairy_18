# -*- coding: utf-8 -*-
{
    'name': "BDFP VDS TDS",

    'summary': "VDS TDS Calculation Module",

    'description': """ """,

    'author': "MISL",

    'category': 'Uncategorized',
    'version': '18.0.0.10',
    'license': 'LGPL-3',

    'depends': ['base', 'mail', 'account', 'purchase', 'bdfp_account', 'brac_procurement'],

    'data': [
        'security/ir.model.access.csv',
        'views/vds_tds_category_view.xml',
        'views/purchase_order_view.xml',
        'views/account_payment.xml',
        'views/account_move.xml',
        'views/product_template.xml',
    ],
}
