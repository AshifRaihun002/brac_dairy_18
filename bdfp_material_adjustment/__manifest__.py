# -*- coding: utf-8 -*-
{
    'name': "BDFP Material Adjustment",

    'summary': "BDFP Material Adjustment Module",

    'description': """ """,

    'author': "MISL",

    'category': 'Uncategorized',
    'version': '18.0.0.5',
    'license': 'LGPL-3',

    'depends': ['base', 'mail', 'product', 'stock', 'bdfp_stock', 'nm_approval'],

    'data': [
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'views/raw_material_adjustment_view.xml',
        'views/generator_configuration.xml',
        'views/material_consumption.xml',
        'wizard/send_back_form.xml',
    ],
}
