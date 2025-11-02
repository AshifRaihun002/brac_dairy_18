from odoo import models, fields, api, _


class AccountMove(models.Model):
    _inherit = 'account.move'

    bulk_cash_requisition_id = fields.Many2one('bulk.cash.requisition', string='Master Cash Requisition')
    cash_requisition_id = fields.Many2one('cash.requisition', string='Cash Requisition')


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    bulk_cash_requisition_id = fields.Many2one('bulk.cash.requisition', string='Master Cash Requisition')
    cash_requisition_id = fields.Many2one('cash.requisition', string='Cash Requisition')
