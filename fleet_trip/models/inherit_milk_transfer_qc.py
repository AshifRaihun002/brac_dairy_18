# -*- coding: utf-8 -*-

from odoo import models, fields, api


class MilkTransferQCInherit(models.Model):
    _inherit = 'milk.transfer'

    # QC fields
    qc_ids = fields.One2many('milk.delivery.qc', 'milk_transfer_id', string='Quality Checks')
    qc_count = fields.Integer(string='QC Count', compute='_compute_qc_count', store=True)
    qc_done = fields.Boolean(string='QC Done', compute='_compute_qc_done', store=True)

    @api.depends('qc_ids')
    def _compute_qc_count(self):
        """Compute the number of QC records"""
        for record in self:
            record.qc_count = len(record.qc_ids)

    @api.depends('qc_ids')
    def _compute_qc_done(self):
        """Check if QC is done for any chamber"""
        for record in self:
            record.qc_done = bool(record.qc_ids)

    def action_open_qc_wizard(self):
        """Open QC wizard"""
        self.ensure_one()
        return {
            'name': 'Quality Check',
            'type': 'ir.actions.act_window',
            'res_model': 'milk.delivery.qc.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_milk_transfer_id': self.id,
            }
        }

    def action_view_qc_records(self):
        """View all QC records"""
        self.ensure_one()
        return {
            'name': 'Quality Check Records',
            'type': 'ir.actions.act_window',
            'res_model': 'milk.delivery.qc',
            'view_mode': 'list,form',
            'domain': [('milk_transfer_id', '=', self.id)],
            'context': {'default_milk_transfer_id': self.id}
        }

