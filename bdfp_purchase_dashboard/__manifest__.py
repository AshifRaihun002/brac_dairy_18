# -*- coding: utf-8 -*-
{
    "name": "Bdfp Dashboard",
    'summary': 'Dashboard for Purchase Order',
    'description': '''
  ''',
    'author': 'Asadullah Al Noman',
    'maintainer': 'MISL',
    'category': 'Uncategorized',
    'version': '18.0.0.2',
    'license': 'LGPL-3',
    "depends": ["base", "mail", 'purchase'],
    "data": [
        "views/menus.xml"
    ],
    "assets": {
        'web.assets_backend': [
            'bdfp_purchase_dashboard/static/src/js/purchase_dashboard.js',
            'bdfp_purchase_dashboard/static/src/xml/purchase_dashboard_template.xml',

        ]
    },
    "license": "LGPL-3",
    "installable": True,
    "auto_install": False,
    "application": True
}
