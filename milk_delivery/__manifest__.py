{
    'name': 'Milk Delivery',
    'version': '18.0.1.1.10',
    'category': 'Operations',
    'summary': 'Milk Tanker Requisition and Transfer Management',
    'description': """
        Manage milk tanker requisitions and transfers with approval workflow.
    """,
    'author': 'Mir Info Systems Ltd.',
    'website': 'https://www.mirinfosys.com',
    'depends': [
        'base',
        'mail',
        'uom',
        'product',
        'account',  # For invoice creation
        'producer_management',  # For approval.line and approval.history models
        'milk_collection',  # For price chart and settings
        'bdfp_stock',  # For is_milk field on product
        'farmer_bill'  # For commission and carrying_cost fields
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/security.xml',
        'security/multi_company_rules.xml',
        'data/tank_requisition_sequence.xml',
        'data/milk_transfer_sequence.xml',
        'views/action_menu_views.xml',
        'views/tank_requisition_views.xml',
        'views/milk_transfer_views.xml',
        'views/milk_transfer_invoice_wizard_views.xml',
        'views/qc_chemical_consumption_views.xml',
        'views/res_config_settings.xml',
        'report/print_challan_report_pdf.xml',
        'views/tanker_send_back_wizard_views.xml',
        # 'report/milk_transfer_report.xml',
    ],
    'license': 'LGPL-3',
    'installable': True,
    'auto_install': False,
}
