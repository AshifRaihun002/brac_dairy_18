# -*- coding: utf-8 -*-
{
    'name': "comparative_statement",

    'summary': " Comparative Statement",

    'description': """
    Comparative Statement
    """,

    'author': "MISL",
    'website': "https://www.mirinfosys.com",

    # for the full list
    'category': 'comparative_statement',

    'version': '18.0.1.6.5',
    # any module necessary for this one to work correctly
    'depends': ['product', 'brac_procurement', 'brac_dairy_report_header'],

    # always loaded
    'data': [
        'security/comparative_statement_security.xml',
        'security/ir.model.access.csv',
        'security/multi_company_rules.xml',

        # 'security/ir.rule.xml',
        'data/cs_sequence.xml',
        'data/qo_sequence.xml',

        'views/res_framework_agreement.xml',
        'views/quotation_order_views.xml',
        'views/comparative_statement_views.xml',
        'views/menu_item_view.xml',
        'views/cs_quotation_order_vendor_view.xml',
        'views/request_for_quotation.xml',
        'views/cs_send_back.xml',
        'views/purchase_order.xml',
        'views/noal_process_brac.xml',
        'views/lc_payment_term.xml',

        'wizard/price_negotiation.xml',
        'wizard/addition_cost_wizard_view.xml',
        'wizard/archive_reason_wizard.xml',
        'wizard/qo_reject_reason.xml',
        'wizard/wizard_for_rfq_price_negotiation.xml',

        'report/comparative_statement_action.xml',
        'report/comparative_statement_report_template.xml',
        'data/comparative_statement_mail_template.xml',
    ],

    'assets': {
        'web.assets_backend': [
            'comparative_statement/static/description/**/*',
        ],
    },
    'license': 'LGPL-3',
}
