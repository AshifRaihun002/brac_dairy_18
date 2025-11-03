# -*- coding: utf-8 -*-
{
    "name": "Bdfp Dashboard",
    'summary': 'Dashboard for Milk Procurement',
    'description': '''
  ''',
    'author': 'Asadullah Al Noman',
    'maintainer': 'MISL',
    'category': 'Uncategorized',
    'version': '18.0.0.2',
    'license': 'LGPL-3',
    "depends": ["base", "mail", 'milk_collection', 'purchase'],
    "data": [
        "views/menus.xml"
    ],
    "assets": {
        'web.assets_backend': [
            'bdfp_milk_procurement/static/src/js/milk_procurement_dashboard.js',
            'bdfp_milk_procurement/static/src/js/purchase_dashboard.js',
            'bdfp_milk_procurement/static/src/xml/milk_procurement_dashboard.xml',
            'bdfp_milk_procurement/static/src/js/hierarchy_dashboard.js',
            'bdfp_milk_procurement/static/src/xml/hierarchy_dashboard.xml',
            'bdfp_milk_procurement/static/src/xml/purchase_dashboard_template.xml',

        ]
    },
    "license": "LGPL-3",
    "installable": True,
    "auto_install": False,
    "application": True
}
