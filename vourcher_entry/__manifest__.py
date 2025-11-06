{
    'name': 'Brac Voucher Management',
    'version': '18.0.0.3',

    'category': 'Account',
    'sequence': 1,
    'summary': 'Manage Voucher Entry',
    'description': """Module for Brac Dairy Voucher Management.""",
    'author': 'MISL',
    'depends': ['base', 'hr', 'mail', 'analytic', 'account_accountant', 'account', 'brac_procurement'],
    'data': [
        'data/voucher_entry_seq.xml',
        'security/ir.model.access.csv',
        'security/ir.rule.xml',
        'report/voucher_entry_report_action.xml',
        'views/voucher_entry_view.xml',
        'wizard/voucher_send_back_view.xml',
        'report/credit_voucher_report.xml',
        'report/debit_voucher_report.xml',
        'report/transfer_voucher_report.xml',
        'report/journal_voucher_report.xml',
    ],
    'application': True,
}
