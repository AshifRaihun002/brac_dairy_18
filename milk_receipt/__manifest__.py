# -*- coding: utf-8 -*-

{
    'name': "Milk Receipt",
    'summary': "Milk Receipt Proccess",
    'description': """
    The Milk Receipt module will help user to mnage their tanker gate entry exit and milk quality ensure and measurement
    """,

    'author': "Mir Info System, Md Raihan Alam",

    'category': 'Uncategorized',
    'version': '18.0.0.3.9',
    'license': 'LGPL-3',

    # any module necessary for this one to work correctly
    'depends': [
        'base', 'product', 'stock', 'contacts', 'nm_approval', 'fleet', 'fleet_management', 'fleet_trip', 'mail',
        'portal', 'web', 'web_tour', 'brac_dairy_report_header', 'milk_delivery'
    ],

    # always loaded
    'data': [
        # Security and access
        'security/dairy_milk_receipt_security.xml',
        'security/ir.model.access.csv',
        'security/silo_management_security.xml',
        
        # Data files
        'data/sequence_data.xml',
        'data/cip_sequence.xml',
        'data/cip_cron.xml',
        
        # Views (must be loaded before menu items that reference them)
        'views/silo_management_views.xml',
        'views/fleet_cip_views.xml',
        'views/tanker_entry_in_new.xml',
        'views/tanker_out_views.xml',
        'views/quality_check_custom_views.xml',
        'views/quality_check_custom_line_views.xml',
        'views/weight_management_view.xml',
        'views/tanker_qc_views.xml',
        'views/inherit_challan_views.xml',
        'views/res_config_views.xml',
        'views/milk_unloading_views.xml',
        'views/factory_milk_price_chart_view.xml',
        'views/fleet_trip_views.xml',
        'views/fleet_trip_cip_views.xml',
        'views/stock_inherited.xml',
        'views/fat_snf_view.xml',
        'views/credit_note_view.xml',

        # Menu items (must be loaded after all views and actions they reference)
        'views/menu_items.xml',

        #wizard
        'wizard/milk_qc_report_wizard_view.xml',
        'wizard/silo_wise_milk_received_wizard_view.xml',
        'wizard/daily_milk_received_statement_wizard_view.xml',
        'wizard/milk_tanker_qc_wizard_view.xml',

        #reports
        'reports/milk_qc_report_action.xml',
        'reports/milk_qc_report_template.xml',
        'reports/daily_milk_received_statement_report_template.xml',
    ],
    'installable': True,
    'application': True,
}
