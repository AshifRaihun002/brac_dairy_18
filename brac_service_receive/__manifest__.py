# -*- coding: utf-8 -*-

{
    "name": "BRAC Sales Advance Management",
    "summary": "Sales Advance Management",
    "description": """BRAC Service""",
    "author": "MISL",
    "website": "https://www.mirinfosys.com",
    "version": "18.0.0.0.1",
    # any module necessary for this one to work correctly
    "depends": ["base", "mail","purchase", "account","stock"],
    # always loaded
    "data": [
        'security/srn_access_group.xml',
        'security/ir.model.access.csv',
        'data/service_receive_sequence.xml',
        'views/service_receive_note_view.xml',
    ],
    "license": "LGPL-3",
}