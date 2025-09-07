{
    'name': "Send Back Process",
    'summary': "Reusable send back wizard & process for any model",
    'author': "Mehedi Khan",
    'depends': ['base', 'nm_approval'],
    'data': [
        'security/ir.model.access.csv',
        'views/approval_history_views.xml',
        # 'views/send_back_wizard_views.xml',

        'wizard/send_back_wizard_views.xml',
    ],
    'version': "1.0",
    'installable': True,
    'application': False,
}
