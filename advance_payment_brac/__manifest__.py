# -*- coding: utf-8 -*-

{
    "name": "BRAC Sales Advance Management",
    "summary": "Sales Advance Management",
    "description": """PASHA Sales Advance Management""",
    "author": "MISL",
    "website": "https://www.mirinfosys.com",
    "version": "18.0.0.0.11",
    # any module necessary for this one to work correctly
    "depends": ["base", "mail", "portal", "brac_procurement", "sale", "account",'nm_approval','bdfp_account', 'comparative_statement'],
    # always loaded
    "data": [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/sequence.xml',
        # 'views/sale_order_view.xml',
        # 'views/advance_management_view.xml',
        'views/account_payment_view.xml',
        # 'views/account_move_view.xml',
        'views/res_config_settings.xml',
        'views/inherit_purchase_order_view.xml',
        # 'wizard/advance_adjustment_wizard.xml',
        # 'wizard/return_so_advance_wizard_view.xml',
        # 'wizard/return_po_advance_wizard_view.xml',
    ],
    "license": "LGPL-3",
}

