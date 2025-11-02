# -*- coding: utf-8 -*-

{
    "name": "BDFP Fixed Asset",
    "summary": "Asset Management for BDFP",
    "description": """BDFP Fixed Asset.""",
    "author": "MISL",
    "website": "https://www.mirinfosys.com",
    "version": "18.0.0.1",

    "depends": ["base", "mail", "account", "product", "account_accountant", "account_asset"],

    "data": [
        "views/account_move_view.xml",
        'views/account_asset_view.xml',
        'views/product_product_view.xml'
    ],
    "license": "LGPL-3",
}

