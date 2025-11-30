# -*- coding: utf-8 -*-
{
    'name': "Farmer Bill Generation",

    'summary': "Farmer Bill Generation Module",

    'description': """ """,

    'author': "MISL",

    'category': 'Uncategorized',
    'version': '18.0.0.26',
    'license': 'LGPL-3',

    'depends': ['base', 'mail', 'milk_collection', 'organizational_structure', 'loan_management', 'producer_management',
                'farmer_bonus', 'account', 'account_accountant', 'bdfp_sms'],

    'data': [
        'security/ir.model.access.csv',
        'security/security_groups.xml',
        'data/sequence.xml',
        'views/farmer_bill_view.xml',
        'views/res_config_settings.xml',
        'views/additional_addition_deduction.xml',
        'views/farmer_loan_service_others_view.xml',
        'views/milk_incentive.xml',
        'wizard/views_farmer_bill_add_deduct_wizard_excel.xml',
        # 'wizard/views_farmer_bill_report_wizard_pdf.xml',
        'report/weekly_milk_bill_report.xml',
        'wizard/member_passbook_report_wizard_view.xml'
    ],
}
