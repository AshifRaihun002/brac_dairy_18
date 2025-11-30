# -*- coding: utf-8 -*-
{
    'name': "Organizational Structure",

    'summary': "Organizational structure for Chilling Centers",

    'description': """ """,

    'author': "MISL",

    'category': 'Uncategorized',
    'version': '18.0.0.7',
    'license': 'LGPL-3',

    'depends': ['base', 'mail', 'portal', 'stock', 'contacts'],

    'data': [
        'data/data_localization.xml',
        'security/security_groups.xml',
        'security/ir.model.access.csv',
        'views/district_view.xml',
        'views/bank_views.xml',
        'views/organizational_view.xml'
    ],
}
