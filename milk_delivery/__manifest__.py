# -*- coding: utf-8 -*-
{
    'name': "Milk Delivery",

    'summary': "Requisition for tanker",

    'description': """
The chilling center user will raise a requisition for a milk tanker, which will be sent to the Area 
Manager for approval.
    """,

    'author': "Mir Info System",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/15.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Uncategorized',
    'version': '18.0.0.0.15',
    'license': 'LGPL-3',

    # any module necessary for this one to work correctly
    'depends': ['product', 'contacts', 'nm_approval', 'fleet', 'stock', 'base'],

    # always loaded
    'data': [
        'security/ir.model.access.csv',
        'data/tank_requisition_sequence.xml',
        'data/milk_transfer_sequence.xml',
        'views/action_menu_views.xml',
        'views/tank_requisition_views.xml',
        'views/fleet_vehicle_inherit_view.xml',
        'views/milk_transfer_views.xml',
        'views/res_config_settings.xml',
        'report/print_challan_report_pdf.xml',
        # 'report/milk_transfer_report.xml',
    ],
}
