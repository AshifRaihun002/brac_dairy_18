# -*- coding: utf-8 -*-

{
    "name": "BRAC Service Management",
    "summary": "Service Service Management",
    "description": """BRAC Service""",
    "author": "MISL",
    "website": "https://www.mirinfosys.com",
    "version": "18.0.1.0.5",
    # any module necessary for this one to work correctly
    "depends": ["base", "mail","purchase", "account","stock", "brac_dairy_report_header"],
    # always loaded
    "data": [
        'security/srn_access_group.xml',
        'security/ir.model.access.csv',
        'data/service_receive_sequence.xml',
        'views/service_receive_note_view.xml',

        'reports/invoice_report_action.xml',
        'reports/invoice_report_template.xml',
    ],
    "license": "LGPL-3",
}