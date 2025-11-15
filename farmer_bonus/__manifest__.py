# -*- coding: utf-8 -*-
{
    'name': 'Farmer Bonus',
    'version': '18.0.0.1.7',
    'summary': 'Manage and automate farmer bonus allocation and reporting for dairy collection centers',
    'description': '''
        Farmer Bonus module helps dairy cooperatives and collection centers manage bonus schemes for milk producers.
        Key features:
        - Define bonus rules and rates based on quantity, quality, or custom criteria.
        - Record and allocate bonuses per farmer, linked to milk collection or invoices.
        - Automatic computation of bonuses from collection lines with manual adjustment support.
        - Periodic summary reports and printable statements for farmers.
=        - Access control and security for bonus management roles.

        Typical users: farm managers, accountants, and operations staff managing producer incentives.
    ''',
    'category': 'Uncategorized',
    'author': 'Mir Info system',
    'company': 'Mir Info system',
    'maintainer': 'Mir Info system',
    'website': 'https://mirinfosys.com',
        'depends': ['base', 'mail', 'milk_collection', 'account'],
    'data': [
        'security/farmer_bonus_security.xml',
        'security/ir.model.access.csv',
        'data/farmer_bonus_sequence.xml',
        'views/farmer_bonus_views.xml',
        'views/farmer_bonus_batch_views.xml',
        'views/farmer_bonus_batch_line_views.xml',
        'views/farmer_holiday_views.xml',
        'views/farmer_due_views.xml',
        'views/bonus_time_range_views.xml',
        'views/bonus_res_config_settings_view.xml',
        'views/menu_views.xml',
        'wizard/views_bonus_master_roll_pdf_report.xml',
        'wizard/views_excess_bonus_report_wizard.xml',
        'wizard/views_bonus_compare_report_wizard.xml',
        'wizard/monthly_bonus_report_wizard_view.xml',
        'reports/excess_bonus_report_template.xml',
        'reports/bonus_compare_report_template.xml',

    ],
    'license': 'LGPL-3',
    'installable': True,
    'application': True,
    'auto_install': False,
}