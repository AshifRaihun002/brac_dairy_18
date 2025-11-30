# -*- coding: utf-8 -*-
{
    'name': "BDFP Stock",

    'summary': "BDFP Stock Module",

    'description': """ """,

    'author': "MISL",

    'category': 'Uncategorized',
    'version': '18.0.0.10',
    'license': 'LGPL-3',

    'depends': ['base', 'mail', 'product', 'stock', 'account', 'bdfp_account', 'brac_fixed_asset'],

    'data': [
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'views/product_view.xml',
        'views/res_config_settings_view.xml',
        'views/stock_location.xml',
        'views/inter_company_transfer_view.xml',
    ],
}
