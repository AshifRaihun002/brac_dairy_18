# -*- coding: utf-8 -*-
{
    'name': "Milk Collection",

    'summary': "Milk Collection for Chilling Centers",

    'description': """ """,

    'author': "MISL",

    'category': 'Uncategorized',
    'version': '18.0.0.43',
    'license': 'LGPL-3',

    'depends': ['base', 'mail', 'portal', 'organizational_structure', 'producer_management', 'product', 'stock', 'bdfp_stock', 'nm_approval', 'account', 'account_accountant', 'sale', 'sale_stock'],

    'data': [
        'security/ir.model.access.csv',
        'security/record_rules.xml',
        'data/sequence.xml',
        'data/cron_data.xml',
        'views/res_config_settings.xml',
        'views/cleaning_view.xml',
        'views/milk_collection_view.xml',
        'views/milk_price_chart.xml',
        'views/milk_rejection.xml',
        'views/chemical_consumption_view.xml',
        'views/producer_service_sale.xml',
        'views/producer_service.xml',
        'wizards/views_rejection_report_wizard.xml',
        'wizards/views_annual_qty_excel_report.xml',
        'wizards/views_cp_wise_milk_collection_excel_report.xml',
        'wizards/views_avg_daily_milk_collection_yearly_excel_report.xml',
        'wizards/views_milk_given_producer_count_report.xml',
        'wizards/views_cc_wise_milk_collection_report.xml',
        'wizards/views_fat_based_filtration_report.xml',
        'wizards/views_dispatch_sheet_wizard_pdf_report.xml',
        'report/milk_collection_sheet_pdf_report.xml',
        'wizards/views_monthly_bonus_report_excel.xml',
        'wizards/day_wise_quantity_report.xml',
        'wizards/views_category_wise_producer_registration_report.xml',
        'wizards/day_wise_quantity_report.xml',
        'wizards/milk_cleaning_report_wizard_view.xml',
        'wizards/region_wise_report_wizard_view.xml'
    ],
}
