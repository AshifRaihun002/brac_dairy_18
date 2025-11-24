# -*- coding: utf-8 -*-
{
    'name': "BDFP Accounts",

    'summary': "BDFP Accounts Module",

    'description': """ """,

    'author': "MISL",

    'category': 'Uncategorized',
    'version': '18.0.1.0.5',
    'license': 'LGPL-3',

    'depends': ['base', 'mail', 'account', 'accountant', 'purchase'],

    'data': [
        'data/sequence.xml',
        'data/ir_cron.xml',
        'security/ir.model.access.csv',
        'views/res_config_settings_view.xml',
        'views/advance_to_third_party.xml',
        'views/account_move_view.xml',
        'views/account_payment_view.xml',
        'views/product_category_view.xml',
        'views/inter_company_fund_transfer_view.xml',
        'wizard/account_payment_register_view.xml',
        'wizard/payment_wizard_view.xml',
        'wizard/sent_back_wizard_view.xml',
    ],
}
