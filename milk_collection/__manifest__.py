# -*- coding: utf-8 -*-
{
    'name': "Milk Collection",

    'summary': "Milk Collection for Chilling Centers",

    'description': """ """,

    'author': "MISL",

    'category': 'Uncategorized',
    'version': '18.0.0.1',
    'license': 'LGPL-3',

    'depends': ['base', 'mail', 'portal', 'organizational_structure'],

    'data': [
        'security/ir.model.access.csv',
        'security/record_rules.xml',
        'data/sequence.xml',
        'views/cleaning_view.xml',
        # 'views/milk_collection_view.xml'
    ],
}
