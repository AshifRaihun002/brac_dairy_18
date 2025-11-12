# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
{
    'name': 'Brac Purchase Requisition',
    'version': '18.0.1.6.4',

    'category': 'Purchase',
    'summary': ' Purchase Requisition in Odoo 18',
    'description': 'Purchase Requisition in Odoo 18',
    'sequence': '1',
    'author': 'Mehedi Khan',
    'maintainer': 'MISL',
    'license': 'LGPL-3',

    'depends': [
        'base', 'mail', 'account', 'account_accountant', 'stock', 'uom', 'hr', 'purchase_stock',
        'brac_dairy_report_header',
        'purchase', 'account_budget', 'amount_to_word_bd', 'nm_approval', 'report_xlsx', 'mass_mailing'
    ],

    'data': [
        'security/purchase_requisition_security.xml',
        'security/ir.model.access.csv',
        'security/ir.rule.xml',
        'wizard/send_back_note.xml',
        'wizard/req_to_rfq_view.xml',
        'wizard/req_wizard_view.xml',
        'wizard/rfq_send_back.xml',
        'wizard/delivery_schedule_wizard.xml',
        'wizard/ref_delivery_schedule_wizard.xml',
        'wizard/ref_time_extension.xml',
        'wizard/purchase_register_report_wizard.xml',
        'wizard/review_wizard_view.xml',
        'wizard/stock_pending_report_wizard.xml',
        'wizard/purchase_order_gift_item_wizard.xml',
        'wizard/po_and_supplier_materials_received_info.xml',
        'wizard/requisition_responsible_person.xml',
        'wizard/requisition_purchase_report_wizard_view.xml',

        'data/purchase_requisition_seq.xml',
        'data/req_approval_process.xml',

        'report/purchase_order_bill_report.xml',
        'data/server_action.xml',
        'data/reorder_notification_email_template.xml',
        'data/ir_cron_data.xml',
        'views/approval_config_view_inherit.xml',
        'views/purchase_requisition_view.xml',
        'views/procurement_process.xml',
        'views/request_for_quotation.xml',
        'views/inherit_product_view.xml',
        'views/brac_evalualition_criteria.xml',
        'views/brac_tender_submission.xml',
        'views/brac_tender_template_view.xml',
        'views/brac_terms_condition_view.xml',
        'views/performance_security_template_view.xml',
        'views/noal_template_view.xml',
        'views/notification_award_letter.xml',
        'views/brac_framework_agreement.xml',
        'views/single_source_req.xml',
        'views/product_template.xml',
        'views/inherit_purchase_order_view.xml',
        'wizard/po_delivery_time_extension_wizard.xml',
        'wizard/replenishment_wizard_view.xml',
        'views/supplier_custom_fields.xml',
        'views/inherit_account_move_view.xml',
        'views/stock_picking_inherite_view.xml',
        'views/procurement_plan_view.xml',
        'views/repeat_purchase_config.xml',
        'views/single_source_justification_view.xml',
        'report/brac_purchase_requisition_report_template.xml',  # Report custom paper formate template
        'report/report_purchase_requisition.xml',  # QWeb template file

        'report/replenishment_report_templates.xml',
        # 'report/replenishment_report_views.xml',  # Report action file
        'report/report_notification_award_letter.xml',
        'report/report_request_for_quotation.xml',
        'data/request_for_quotation_mail_template.xml',
        'report/purchase_requisition_action.xml',
        'data/purchase_requisition_mail_template.xml',
        'data/notification_award_letter_email_template.xml',
        'report/brac_framework_agreement_report.xml',
        'report/report_single_source_purchase.xml',
        'data/purchase_order_email_template.xml',
        'report/report_purchase_order.xml',
        'report/purchase_register_report.xml',
    ],

    'assets': {
        'web.assets_backend': [
            'brac_procurement/static/description/**/*',
            'brac_procurement/static/src/css/hight_light_require_fields.css',
            'brac_procurement/static/src/css/report_purchase_requisition.css',
            'brac_procurement/static/src/js/**/*',
        ],
        'web.assets_frontend': [
            'brac_procurement/static/src/css/report_purchase_requisition.css',
        ],
    },
}
