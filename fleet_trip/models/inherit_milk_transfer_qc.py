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

    # Chamber-specific QC status (for readonly control)
    chamber_fc_qc_done = fields.Boolean(
        string="FC Chamber QC Done",
        compute='_compute_chamber_qc_status',
        store=False,
        help="True if FC chamber has been quality checked"
    )
    chamber_mc_qc_done = fields.Boolean(
        string="MC Chamber QC Done",
        compute='_compute_chamber_qc_status',
        store=False,
        help="True if MC chamber has been quality checked"
    )
    chamber_rc_qc_done = fields.Boolean(
        string="RC Chamber QC Done",
        compute='_compute_chamber_qc_status',
        store=False,
        help="True if RC chamber has been quality checked"
    )

    @api.depends('qc_ids', 'qc_ids.chamber_type')
    def _compute_chamber_qc_status(self):
        """Check if each chamber has a QC record"""
        for record in self:
            # Get chamber types that have QC records
            chamber_types = record.qc_ids.mapped('chamber_type')
            record.chamber_fc_qc_done = 'fc' in chamber_types
            record.chamber_mc_qc_done = 'mc' in chamber_types
            record.chamber_rc_qc_done = 'rc' in chamber_types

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

