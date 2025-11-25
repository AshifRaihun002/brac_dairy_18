# -*- coding: utf-8 -*-
{
    'name': "fleet_trip",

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
    'version': '18.0.3.7',
    'license': 'LGPL-3',
    'depends': ['base', 'fleet_management', 'milk_delivery', 'report_xlsx'],

    # always loaded
    'data': [
        'data/ir_sequence.xml',
        'security/ir.model.access.csv',
        # 'security/fleet_vehicle_cip_security.xml',
        'views/fleet_trip_views.xml',
        'views/fleet_trip_cip_views.xml',
        'views/inherit_milk_delivery.xml',
        'views/fleet_trip_vehicle_log.xml',
        'views/inherited_hr_employee_view.xml',
        'views/res_config_setting.xml',
        'views/tanker_requisition_view.xml',
        'views/fleet_driver_activity_log_view.xml',
        'report/driver_activity_log_report_action.xml',
        'wizard/extend_trip_wizard_view.xml',
        'wizard/create_trip_view.xml',
        'wizard/trip_summary_report_wizard_views.xml',
        'views/milk_delivery_qc_views.xml',
        'views/inherit_milk_transfer_qc_views.xml',
        'wizard/dispatch_challan_summary_report_view.xml'

    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
    'migration_scripts': [
        'migrations/18.0.1.0.0/pre-migration.py',
    ],
}
