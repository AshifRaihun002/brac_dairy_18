# -*- coding: utf-8 -*-
{
    'name': "fleet_expense",

    'summary': "Short (1 phrase/line) summary of the module's purpose",

    'description': """
Long description of module's purpose
    """,

    'author': "My Company",
    'website': "https://www.yourcompany.com",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/15.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Uncategorized',
    'version': '1.1',
    'license': 'LGPL-3',

    # any module necessary for this one to work correctly
    'depends': ['base', 'employee_iou', 'hr_expense', 'fleet_trip','fleet_incident'],

    # always loaded
    'data': [
        'security/ir.model.access.csv',
        'views/iou_inherited_view.xml',
        'views/expense_inherited_view.xml',
        'views/account_payment_register_view.xml',

    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
}
