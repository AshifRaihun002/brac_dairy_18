# -*- coding: utf-8 -*-

from odoo import models, fields


class ApprovalConfig(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(
        selection_add=[
            ('cash_requisition', 'Cash Requisition'),
        ],
        ondelete={
            'cash_requisition': 'set default',
        }
    )


class ApprovalHistoryInherit(models.Model):
    _inherit = 'approval.history'

    cash_requisition_id = fields.Many2one(
        'cash.requisition',
        string='Cash Requisition',
        store=True,
        index=True
    )
