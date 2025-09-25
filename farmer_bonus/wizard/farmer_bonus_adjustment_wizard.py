# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import UserError


class FarmerBonusAdjustmentWizard(models.TransientModel):
    _name = 'farmer.bonus.adjustment.wizard'
    _description = 'Farmer Bonus Adjustment Wizard'

    bonus_id = fields.Many2one('farmer.bonus', string='Bonus Record', required=True, readonly=True)
    current_amount_to_pay = fields.Monetary(string='Current Amount to Pay', 
                                           related='bonus_id.amount_to_pay', readonly=True,
                                           currency_field='currency_id')
    
    adjustment_type = fields.Selection([
        ('deduction', 'Deduction'),
        ('allowance', 'Allowance')
    ], string='Adjustment Type', required=True, default='deduction')
    
    amount = fields.Monetary(string='Amount', required=True, currency_field='currency_id',
                            help="Enter the amount to deduct or add as allowance")
    reason = fields.Text(string='Reason', required=True, 
                        placeholder="Please provide a clear reason for this adjustment...")
    
    # Preview fields
    new_amount_to_pay = fields.Monetary(string='New Amount to Pay', compute='_compute_new_amount',
                                       currency_field='currency_id')
    
    # Currency
    currency_id = fields.Many2one('res.currency', related='bonus_id.currency_id', readonly=True)
    
    @api.depends('current_amount_to_pay', 'amount', 'adjustment_type')
    def _compute_new_amount(self):
        """Compute the new amount to pay after adjustment"""
        for record in self:
            if record.adjustment_type == 'deduction':
                record.new_amount_to_pay = record.current_amount_to_pay - record.amount
            elif record.adjustment_type == 'allowance':
                record.new_amount_to_pay = record.current_amount_to_pay + record.amount
            else:
                record.new_amount_to_pay = record.current_amount_to_pay
    
    @api.constrains('amount')
    def _check_amount(self):
        """Validate adjustment amount"""
        for record in self:
            if record.amount <= 0:
                raise UserError("Adjustment amount must be greater than zero.")
            
            if record.adjustment_type == 'deduction' and record.amount > record.current_amount_to_pay:
                raise UserError("Deduction amount cannot be greater than current amount to pay.")
    
    def action_apply_adjustment(self):
        """Apply the bonus adjustment"""
        self.ensure_one()
        
        if not self.reason.strip():
            raise UserError("Please provide a reason for the adjustment.")
        
        # Create adjustment history record
        adjustment_vals = {
            'bonus_id': self.bonus_id.id,
            'adjustment_type': self.adjustment_type,
            'amount': self.amount,
            'reason': self.reason,
            'previous_amount': self.current_amount_to_pay,
            'new_amount': self.new_amount_to_pay,
        }
        
        self.env['farmer.bonus.adjustment'].create(adjustment_vals)
        
        # The amount_to_pay will be automatically recomputed due to the One2many relationship
        
        # Add a message to the bonus record
        adjustment_text = "deducted from" if self.adjustment_type == 'deduction' else "added as allowance to"
        message = f"Amount {adjustment_text} bonus: {self.amount} {self.currency_id.symbol}. Reason: {self.reason}"
        self.bonus_id.message_post(body=message)
        
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }