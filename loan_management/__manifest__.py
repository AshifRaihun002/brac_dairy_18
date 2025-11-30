# -*- coding: utf-8 -*-
{
    'name': "Loan Management",

    'summary': "Loan Management of BDFP",

    'description': """ """,

    'author': "MISL",

    'category': 'Uncategorized',
    'version': '18.0.0.33',
    'license': 'LGPL-3',

    'depends': ['base', 'mail', 'portal', 'organizational_structure', 'producer_management', 'nm_approval', 'account', 'account_accountant', 'milk_collection', 'bdfp_account', 'hr'],

    'data': [
        'security/ir.model.access.csv',
        'security/security_groups.xml',
        'security/record_rules.xml',
        'data/ir_cron.xml',
        'data/sequence.xml',
        'views/res_config_settings_view.xml',
        'views/farmer_loan.xml',
        'views/staff_loan_view.xml',
        'views/staff_loan_modification.xml',
        'wizard/cash_recovery_form.xml',
         # 'wizard/views_farmer_loan_recovery_details_wizard_report.xml',
        'wizard/views_farmer_wise_loan_summary_report.xml',
        'wizard/views_farmer_wise_monthly_due_report.xml',
        'wizard/cc_wise_loan_summary_report.xml',
        'wizard/center_wise_monthly_loan_due_report_view.xml',
        'wizard/farmer_wise_monthly_due_report_view.xml',
        'report/loan_recovery_details_pdf_report.xml',
        'report/loan_status_report.xml',
    ],
}
