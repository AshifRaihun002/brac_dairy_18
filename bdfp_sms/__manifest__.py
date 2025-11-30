# -*- coding: utf-8 -*-
{
    'name': "BDFP SMS",

    'summary': "BDFP SMS Module",

    'description': """ """,

    'author': "MISL",

    'category': 'Uncategorized',
    'version': '18.0.0.0',
    'license': 'LGPL-3',

    'depends': ['base', 'mail'],

    'data': [
        'security/ir.model.access.csv',
        'views/sms_credential_view.xml',
        'views/sms_tracker_view.xml',
        'views/menu.xml',
        'views/res_config_settings.xml',
    ],
}
