# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class BulkCashRequisitionAdjustmentWizard(models.TransientModel):
    _name = 'bulk.cash.requisition.adjustment.wizard'
    _description = 'Bulk Cash Requisition Adjustment Wizard'

    bulk_requisition_id = fields.Many2one(
        'bulk.cash.requisition',
        string='Bulk Requisition',
        required=True,
        readonly=True
    )
    requisition_amount = fields.Monetary(
        string='Requisition Amount',
        related='bulk_requisition_id.requisition_amount',
        readonly=True,
        currency_field='currency_id'
    )
    current_adjustment = fields.Monetary(
        string='Current Adjustment',
        related='bulk_requisition_id.adjustment_amount',
        readonly=True,
        currency_field='currency_id'
    )
    current_final_amount = fields.Monetary(
        string='Current Final Amount',
        related='bulk_requisition_id.final_amount',
        readonly=True,
        currency_field='currency_id'
    )
    
    adjustment_type = fields.Selection([
        ('add', 'Add Amount'),
        ('deduct', 'Deduct Amount'),
        ('set', 'Set Final Amount')
    ], string='Adjustment Type', required=True, default='add')
    
    amount = fields.Monetary(
        string='Amount',
        currency_field='currency_id',
        help="Amount to add or deduct"
    )
    final_amount = fields.Monetary(
        string='Final Amount',
        currency_field='currency_id',
        help="Set the final amount directly"
    )
    adjustment_note = fields.Text(
        string='Adjustment Note',
        required=True
    )
    
    # Preview fields
    new_adjustment = fields.Monetary(
        string='New Adjustment',
        compute='_compute_preview',
        currency_field='currency_id'
    )
    new_final_amount = fields.Monetary(
        string='New Final Amount',
        compute='_compute_preview',
        currency_field='currency_id'
    )
    
    currency_id = fields.Many2one(
        'res.currency',
        related='bulk_requisition_id.currency_id',
        readonly=True
    )

    @api.depends('adjustment_type', 'amount', 'final_amount', 'requisition_amount', 'current_adjustment')
    def _compute_preview(self):
        """Compute preview of new amounts"""
        for record in self:
            if record.adjustment_type == 'add':
                record.new_adjustment = record.current_adjustment + record.amount
                record.new_final_amount = record.requisition_amount + record.new_adjustment
            elif record.adjustment_type == 'deduct':
                record.new_adjustment = record.current_adjustment - record.amount
                record.new_final_amount = record.requisition_amount + record.new_adjustment
            elif record.adjustment_type == 'set':
                record.new_final_amount = record.final_amount
                record.new_adjustment = record.final_amount - record.requisition_amount
            else:
                record.new_adjustment = record.current_adjustment
                record.new_final_amount = record.current_final_amount

    @api.constrains('amount', 'final_amount', 'adjustment_type')
    def _check_amounts(self):
        """Validate amounts"""
        for record in self:
            if record.adjustment_type in ['add', 'deduct']:
                if record.amount <= 0:
                    raise ValidationError(_("Amount must be greater than zero."))
                
                if record.adjustment_type == 'deduct':
                    if record.amount > record.current_final_amount:
                        raise ValidationError(_("Deduction amount cannot be greater than current final amount."))
            
            elif record.adjustment_type == 'set':
                if record.final_amount <= 0:
                    raise ValidationError(_("Final amount must be greater than zero."))

    @api.onchange('adjustment_type')
    def _onchange_adjustment_type(self):
        """Reset amounts when adjustment type changes"""
        self.amount = 0.0
        self.final_amount = self.current_final_amount

    def action_apply_adjustment(self):
        """Apply the adjustment"""
        self.ensure_one()
        
        if not self.adjustment_note.strip():
            raise UserError(_("Please provide an adjustment note."))
        
        # Calculate new adjustment amount
        if self.adjustment_type == 'add':
            new_adjustment = self.current_adjustment + self.amount
        elif self.adjustment_type == 'deduct':
            new_adjustment = self.current_adjustment - self.amount
        elif self.adjustment_type == 'set':
            new_adjustment = self.final_amount - self.requisition_amount
        else:
            new_adjustment = self.current_adjustment
        
        # Update bulk requisition
        self.bulk_requisition_id.write({
            'adjustment_amount': new_adjustment,
            'adjustment_note': self.adjustment_note
        })
        
        # Post message
        adjustment_text = {
            'add': 'added to',
            'deduct': 'deducted from',
            'set': 'set as final amount for'
        }.get(self.adjustment_type, 'adjusted in')
        
        message = f"Amount {adjustment_text} bulk requisition: {abs(new_adjustment)} {self.currency_id.symbol}. Note: {self.adjustment_note}"
        self.bulk_requisition_id.message_post(body=message)
        
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }
