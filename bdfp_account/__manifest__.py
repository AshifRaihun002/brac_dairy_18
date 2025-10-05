# -*- coding: utf-8 -*-
{
    'name': "BDFP Accounts",

    'summary': "BDFP Accounts Module",

    'description': """ """,

    'author': "MISL",

    'category': 'Uncategorized',
    'version': '18.0.0.5',
    'license': 'LGPL-3',

    'depends': ['base', 'mail', 'account', 'accountant'],

    'data': [
        'data/sequence.xml',
        'security/ir.model.access.csv',
        'views/res_config_settings_view.xml',
        'views/advance_to_third_party.xml',
        'views/account_move_view.xml',
        'wizard/payment_wizard_view.xml',
        'wizard/sent_back_wizard_view.xml',
    ],
}
