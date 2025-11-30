# -*- coding: utf-8 -*-
{
    "name": "BDFP Production",
    'summary': 'Production for Milk ',
    'description': '''
  ''',
    'author': 'Md Raihan Alam',
    'maintainer': 'MISL',
    'category': 'Production',
    'version': '18.0.0.1',
    'license': 'LGPL-3',
    "depends": ["base", "mail", "stock", "mrp","quality" ,"quality_control", "quality_mrp"],
    "data": [

        # "security/security_group.xml",
        "security/ir.model.access.csv",
        "views/quality_check_views.xml",
        "views/production_form_view_inherit.xml",
        "views/production_plant_views.xml",
        "views/menus.xml"
    ],
    "assets": {
        'web.assets_backend': [

        ]
    },
    "license": "LGPL-3",
    "installable": True,
    "auto_install": False,
    "application": True
}
