# -*- coding: utf-8 -*-
{
    'name': "Producer Management",

    'summary': "Farmer & Society Manager Registration for Chilling Centers",

    'author': "MISL",

    'category': 'Uncategorized',
    'version': '18.0.0.1.26',
    'license': 'LGPL-3',

    'depends': ['base', 'contacts', 'nm_approval', 'organizational_structure', 'stock'],

    'data': [
        'security/ir.model.access.csv',
        'security/record_rules.xml',
        'data/data_sequence.xml',
        'data/ir_cron_farmer_deactivation.xml',
        'data/mail_template_farmer_deactivation.xml',
        # 'data/producer_activation_sequence.xml',
        'views/producer_registration_views.xml',
        'views/producer_survey.xml',
        'views/producer_transfer_views.xml',
        'views/producer_status_change_views.xml',
        'views/model_farmer_views.xml',
        'views/res_partner_view.xml',
        'views/action_menu_views.xml',
        'views/res_config_settings.xml',

        'wizard/send_back_wizard_view.xml',
        'wizard/views_new_add_and_drop_wizard_report_excel.xml'
    ],
    'demo': [
        'demo/model_farmer_data.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}
