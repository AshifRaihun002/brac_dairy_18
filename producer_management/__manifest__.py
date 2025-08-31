# -*- coding: utf-8 -*-
{
    'name': "Producer Management",

    'summary': "Farmer & Society Manager Registration for Chilling Centers",

    'description': """
This module provides a registration system for farmers and society managers 
under specific chilling centers.

Key Features:
- Farmers and society managers can be registered by chilling center users.
- Each user can only create/read/update records of their own chilling center.
- Stores producer details: personal info, village, post office, upazila, district, NID, mobile, nationality, gender, marital status.
- Includes animal information and daily milk production capacity.
- Payment details with dynamic fields for Bank or Bkash.
- Profile image support similar to Contacts module.
- Secure access control via record rules and company-based restrictions.
    """,

    'author': "MISL",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/15.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Uncategorized',
    'version': '18.0.0.1',
    'license': 'LGPL-3',

    # any module necessary for this one to work correctly
    'depends': ['base', 'contacts', 'nm_approval'],

    # always loaded
    'data': [
        'security/ir.model.access.csv',
        'data/data_sequence.xml',
        'data/data_localization.xml',
        'views/producer_registration_views.xml',
        'views/action_menu_views.xml',
        'views/localization_views.xml',
        'views/producer_transfer_views.xml',
        # 'views/inherit_approval_views.xml',

    ],
}
