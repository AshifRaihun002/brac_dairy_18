# -*- coding: utf-8 -*-
{
    'name': 'Farmer Payment Management',
    'version': '18.0.1.1.3',
    'category': 'Accounting/Payment',
    'summary': 'Payment processing for farmer bonus and Bill batches with journal reconciliation',
    'description': """
                   Bonus Payment Management
                   ========================

                   This module provides specialized payment processing for farmer bonus batches with:
                   - Direct integration with farmer bonus batch system
                   - Automatic journal entry reconciliation
                   - Farmer-grouped payment processing
                   - State synchronization between bonuses and payments
                   - Comprehensive audit trail

                   Key Features:
                   - Select posted bonus batches for payment
                   - Automatic loading of farmers and amounts
                   - Journal entry reconciliation instead of duplication
                   - Batch completion tracking
                   - Payment validation and error handling
                   - Multi-farmer payment processing
                   - Accounting integration with proper reconciliation
                       """,
    'author': 'MISL',
    'website': 'https://www.mirinfosys.com',
    'depends': [
        'base',
        'mail',
        'account',
        'farmer_bonus',
        'farmer_bill'
    ],
    'data': [
        'data/sequence_data.xml',
        'data/server_actions.xml',
        'security/ir.model.access.csv',
        'views/bonus_payment_views.xml',
        'views/menu_views.xml',
        'views/farmer_bonus_batch_views.xml',
        'views/res_config_settings.xml',
        'views/farmer_bill_view.xml',
        'wizard/views_bonus_payment_advice_wizard.xml',
        'report/payment_report.xml'
    ],
    'demo': [],
    'installable': True,
    'auto_install': False,
    'application': True,
    'license': 'LGPL-3',
}
