# -*- coding: utf-8 -*-
{
    'name': "fleet_incident",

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
    'version': '18.0.1.1.4',
    'license': 'LGPL-3',

    # any module necessary for this one to work correctly
    'depends': ['base', 'fleet', 'fleet_trip', 'report_xlsx', 'web'],

    # always loaded
    'data': [
        'security/ir.model.access.csv',
        'data/ir_sequence.xml',
        'report/rm_release_note_pdf_report.xml',
        'report/fuel_receive_pdf_report.xml',
        'views/views.xml',
        'views/inherited_views.xml',
        'wizard/incident_resolvement.xml',
        'wizard/fuel_receive_report_wizard_views.xml',
        'wizard/fleet_vehicle_report_wizard.xml',
    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
}
