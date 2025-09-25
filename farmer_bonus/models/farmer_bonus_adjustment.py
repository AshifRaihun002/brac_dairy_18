# -*- coding: utf-8 -*-

from odoo import api, fields, models


class FarmerBonusAdjustment(models.Model):
    _name = 'farmer.bonus.adjustment'
    _description = 'Farmer Bonus Adjustment History'
    _order = 'create_date desc'
    _rec_name = 'adjustment_type'

    bonus_id = fields.Many2one('farmer.bonus', string='Bonus Record', required=True, ondelete='cascade')
    adjustment_type = fields.Selection([
        ('deduction', 'Deduction'),
        ('allowance', 'Allowance')
    ], string='Adjustment Type', required=True)
    
    amount = fields.Monetary(string='Amount', required=True, currency_field='currency_id')
    reason = fields.Text(string='Reason', required=True)
    
    # Computed fields for display
    previous_amount = fields.Monetary(string='Previous Amount', required=True, currency_field='currency_id')
    new_amount = fields.Monetary(string='New Amount', required=True, currency_field='currency_id')
    
    # User tracking
    user_id = fields.Many2one('res.users', string='Adjusted By', required=True, default=lambda self: self.env.user)
    adjustment_date = fields.Datetime(string='Adjustment Date', required=True, default=fields.Datetime.now)
    
    # Currency
    currency_id = fields.Many2one('res.currency', related='bonus_id.currency_id', readonly=True)
    
    # Related fields for easy access
    farmer_id = fields.Many2one('res.partner', related='bonus_id.farmer_id', readonly=True, store=True)
    batch_id = fields.Many2one('farmer.bonus.batch', related='bonus_id.batch_id', readonly=True, store=True)