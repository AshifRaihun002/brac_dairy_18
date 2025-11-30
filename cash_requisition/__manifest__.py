# -*- coding: utf-8 -*-
{
    'name': 'Cash Requisition',
    'version': '18.0.0.0.10',
    'summary': 'Manage cash requisitions for chilling centers with approval workflow',
    'description': '''
        Cash Requisition module helps manage cash requirements for chilling centers.
        Key features:
        - Create cash requisitions by chilling center with amount and purpose
        - Multi-company support with company-wise requisitions
        - Approval workflow: confirm, submit for approval, approve
        - Area managers can create bulk cash requisitions from selected approved requisitions
        - Adjustable amounts in bulk requisitions
        - Linked to organizational structure
        
        Typical users: chilling center managers, area managers, finance team
    ''',
    'category': 'Accounting',
    'author': 'Mir Info system',
    'company': 'Mir Info system',
    'maintainer': 'Mir Info system',
    'website': 'https://mirinfosys.com',
    'depends': ['base', 'mail', 'account', 'nm_approval', 'bdfp_account'],
    'data': [
        'security/ir.model.access.csv',
        'data/cash_requisition_sequence.xml',
        'data/cash_requisition_mail_template.xml',
        'views/cash_requisition_views.xml',
        'views/bulk_cash_requisition_views.xml',
        'views/menu_views.xml',
        'wizard/disbursement_view.xml',
    ],
    'license': 'LGPL-3',
    'installable': True,
    'application': True,
    'auto_install': False,
}
