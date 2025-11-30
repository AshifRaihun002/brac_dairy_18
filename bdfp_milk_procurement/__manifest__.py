# -*- coding: utf-8 -*-
{
    "name": "Bdfp Dashboard",
    'summary': 'Dashboard for Milk Procurement',
    'description': '''
  ''',
    'author': 'Asadullah Al Noman',
    'maintainer': 'MISL',
    'category': 'Uncategorized',
    'version': '18.0.0.10',
    'license': 'LGPL-3',
    "depends": ["base", "mail", 'milk_collection', 'purchase', 'producer_management', 'organizational_structure', 'milk_delivery', 'farmer_bonus', 'farmer_bill', 'loan_management'],
    "data": [
        "security/security_groups.xml",
        "views/menus.xml"
    ],
    "assets": {
        'web.assets_backend': [
            'bdfp_milk_procurement/static/src/js/milk_procurement_dashboard.js',
            'bdfp_milk_procurement/static/src/xml/milk_procurement_dashboard.xml',
            'bdfp_milk_procurement/static/src/js/hierarchy_dashboard.js',
            'bdfp_milk_procurement/static/src/xml/hierarchy_dashboard.xml'

        ]
    },
    "license": "LGPL-3",
    "installable": True,
    "auto_install": False,
    "application": True
}
