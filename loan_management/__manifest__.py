# -*- coding: utf-8 -*-
{
    'name': "Loan Management",

    'summary': "Loan Management of BDFP",

    'description': """ """,

    'author': "MISL",

    'category': 'Uncategorized',
    'version': '18.0.0.12',
    'license': 'LGPL-3',

    'depends': ['base', 'mail', 'portal', 'organizational_structure', 'producer_management', 'nm_approval', 'account', 'account_accountant', 'milk_collection', 'bdfp_account'],

    'data': [
        'security/ir.model.access.csv',
        'security/record_rules.xml',
        'data/ir_cron.xml',
        'data/sequence.xml',
        'views/res_config_settings_view.xml',
        'views/farmer_loan.xml',
        'views/staff_loan_view.xml',
        'views/staff_loan_modification.xml',
        'wizard/cash_recovery_form.xml'
    ],
}
