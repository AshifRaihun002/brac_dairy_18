# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class BonusPaymentLine(models.Model):
    _name = 'bonus.payment.line'
    _description = 'Bonus Payment Line'
    _order = 'payment_id, sequence, id'

    # Basic Information
    payment_id = fields.Many2one(
        'bonus.payment',
        string='Payment',
        required=True,
        ondelete='cascade',
        index=True
    )

    sequence = fields.Integer(
        string='Sequence',
        default=10,
        help="Sequence for ordering payment lines"
    )

    # Partner Information
    partner_id = fields.Many2one(
        'res.partner',
        string='Farmer',
        required=True,
        domain=[('is_company', '=', False)],
        help="Farmer receiving the bonus payment"
    )

    # Link to Batch Line (source of data)
    batch_line_id = fields.Many2one(
        'farmer.bonus.batch.line',
        string='Batch Line',
        readonly=True,
        help="Source batch line with pre-computed amounts"
    )

    # Payment Amount Fields
    actual_amount = fields.Monetary(
        string='Actual Amount',
        currency_field='currency_id',
        readonly=True,
        help="Actual amount available to pay (from batch line calculation)"
    )
    
    amount = fields.Monetary(
        string='Payment Amount',
        currency_field='currency_id',
        required=True,
        help="Amount to pay to this farmer (cannot exceed actual amount)"
    )
    
    due_amount = fields.Monetary(
        string='Due Amount',
        currency_field='currency_id',
        compute='_compute_due_amount',
        store=True,
        help="Remaining amount not being paid (actual_amount - amount)"
    )

    currency_id = fields.Many2one(
        related='payment_id.currency_id',
        string='Currency',
        readonly=True
    )

    # Description
    description = fields.Text(
        string='Description',
        help="Description of what this payment covers"
    )

    # Related Bonus Records (from batch line)
    bonus_ids = fields.Many2many(
        'farmer.bonus',
        string='Related Bonuses',
        related='batch_line_id.bonus_ids',
        readonly=True,
        help="Bonus records this payment line covers (from batch line)"
    )

    # Computed Fields (from batch line - no recalculation needed)
    bonus_count = fields.Integer(
        string='Number of Bonuses',
        related='batch_line_id.bonus_count',
        readonly=True,
        store=True
    )

    bonus_periods = fields.Char(
        string='Bonus Periods',
        related='batch_line_id.bonus_periods',
        readonly=True,
        store=True,
        help="Summary of bonus periods covered"
    )

    total_gross_bonus = fields.Monetary(
        string='Total Gross Bonus',
        currency_field='currency_id',
        related='batch_line_id.total_gross_bonus',
        readonly=True,
        store=True,
        help="Sum of gross bonus amounts (from batch line)"
    )

    total_net_bonus = fields.Monetary(
        string='Total Net Bonus',
        currency_field='currency_id',
        related='batch_line_id.total_net_bonus',
        readonly=True,
        store=True,
        help="Sum of net bonus amounts (from batch line)"
    )

    total_deductions = fields.Monetary(
        string='Total Deductions',
        currency_field='currency_id',
        related='batch_line_id.total_deductions',
        readonly=True,
        store=True,
        help="Sum of all deductions (from batch line)"
    )

    # Additional amount fields from batch line
    eligible_amount = fields.Monetary(
        string='Eligible Amount',
        currency_field='currency_id',
        related='batch_line_id.eligible_amount',
        readonly=True,
        store=True,
        help="Eligible bonus amount (auto-approved)"
    )

    non_eligible_amount = fields.Monetary(
        string='Non-Eligible Amount',
        currency_field='currency_id',
        related='batch_line_id.non_eligible_amount',
        readonly=True,
        store=True,
        help="Non-eligible bonus amount (requires approval)"
    )

    non_eligible_approved = fields.Boolean(
        string='Non-Eligible Approved',
        related='batch_line_id.non_eligible_approved',
        readonly=True,
        help="Whether non-eligible amount was approved"
    )

    # Journal Entry Information (from batch line)
    has_journal_entries = fields.Boolean(
        string='Has Journal Entries',
        compute='_compute_journal_info',
        store=True,
        help="Indicates if batch line has journal entry"
    )

    batch_line_move_id = fields.Many2one(
        'account.move',
        string='Batch Line Journal Entry',
        related='batch_line_id.move_id',
        readonly=True,
        help="Journal entry from the batch line"
    )

    @api.depends('batch_line_id.move_id')
    def _compute_journal_info(self):
        """Compute journal entry information from batch line"""
        for line in self:
            line.has_journal_entries = bool(line.batch_line_id.move_id)

    # Payment Status
    state = fields.Selection(
        related='payment_id.state',
        string='Payment Status',
        store=True,
        readonly=True
    )

    payment_date = fields.Date(
        related='payment_id.payment_date',
        string='Payment Date',
        store=True,
        readonly=True
    )

    payment_type = fields.Selection(
        related='payment_id.payment_type',
        string='Payment Type',
        store=True)

    company_id = fields.Many2one('res.company', string='Chilling Center', store=True, readonly=True)
    bill_id = fields.Many2one('farmer.bill', string='Farmer Bill Ref', store=True, readonly=True)

    @api.depends('actual_amount', 'amount')
    def _compute_due_amount(self):
        """Compute due amount (actual_amount - amount)"""
        for line in self:
            line.due_amount = line.actual_amount - line.amount

    @api.onchange('batch_line_id')
    def _onchange_batch_line_id(self):
        """Auto-populate fields when batch line is selected"""
        if self.batch_line_id:
            # Set farmer and company from batch line
            self.partner_id = self.batch_line_id.farmer_id
            self.company_id = self.batch_line_id.chilling_center_id
            
            # Set actual amount from batch line paying amount
            self.actual_amount = self.batch_line_id.paying_amount
            
            # Only set initial payment amount if not already set or if amount is 0
            if not self.amount or self.amount == 0:
                self.amount = self.actual_amount
            
            # Set description based on batch line info
            if self.batch_line_id.bonus_periods:
                self.description = f'Bonus payment for {self.batch_line_id.bonus_periods}'
            else:
                self.description = f'Bonus payment - {self.batch_line_id.bonus_count} bonuses'

    @api.onchange('amount')
    def _onchange_amount(self):
        """Validate amount changes"""
        if self.actual_amount and self.amount > self.actual_amount:
            return {
                'warning': {
                    'title': _('Amount Exceeds Limit'),
                    'message': _('Payment amount (%.2f) cannot exceed actual amount (%.2f).') % (self.amount, self.actual_amount)
                }
            }

    @api.constrains('amount', 'actual_amount')
    def _check_amount_limit(self):
        """Validate that payment amount doesn't exceed actual amount"""
        for record in self:
            if record.actual_amount and record.amount > record.actual_amount:
                raise ValidationError(_(
                    'Payment amount (%.2f) cannot exceed actual amount (%.2f).'
                ) % (record.amount, record.actual_amount))

    @api.constrains('amount')
    def _check_amount(self):
        """Validate payment amount"""
        for record in self:
            if record.amount < 0:
                raise ValidationError(_('Payment amount cannot be negative.'))

    @api.constrains('batch_line_id', 'partner_id')
    def _check_batch_line_farmer_consistency(self):
        """Ensure batch line farmer matches payment line farmer"""
        for record in self:
            if record.batch_line_id and record.partner_id:
                if record.batch_line_id.farmer_id != record.partner_id:
                    raise ValidationError(_(
                        'Farmer in payment line (%s) must match farmer in batch line (%s).'
                    ) % (record.partner_id.name, record.batch_line_id.farmer_id.name))

    def unlink(self):
        """Prevent deletion of payment lines with batch line reference"""
        for record in self:
            if record.batch_line_id:
                raise ValidationError(_(
                    'Cannot delete payment line for %s as it is linked to a batch line. '
                    'Use "Load Batch Lines" button to reload from batch instead.'
                ) % record.partner_id.name)
        return super().unlink()

    display_name = fields.Char(
        string='Display Name',
        compute='_compute_display_name',
        store=True
    )

    @api.depends('partner_id', 'amount', 'actual_amount', 'due_amount', 'currency_id', 'bonus_count')
    def _compute_display_name(self):
        """Compute meaningful display names for payment lines"""
        for record in self:
            if record.partner_id:
                name = f'{record.partner_id.name} - {record.amount:,.2f} {record.currency_id.symbol or ""}'
                if record.due_amount > 0:
                    name += f' (Due: {record.due_amount:,.2f})'
                if record.bonus_count:
                    name += f' ({record.bonus_count} bonuses)'
                record.display_name = name
            else:
                record.display_name = f'Payment Line {record.id}'

    def action_view_bonuses(self):
        """View related bonus records"""
        self.ensure_one()

        if not self.bonus_ids:
            return {}

        return {
            'name': _('Related Bonuses - %s') % self.partner_id.name,
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.bonus',
            'domain': [('id', 'in', self.bonus_ids.ids)],
            'view_mode': 'list,form',
            'target': 'current',
            'context': {
                'search_default_group_batch': 1,
            }
        }

    def action_view_batch_line(self):
        """View the source batch line"""
        self.ensure_one()

        if not self.batch_line_id:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('No Batch Line'),
                    'message': _('No batch line is linked to this payment line.'),
                    'type': 'warning',
                }
            }

        return {
            'name': _('Batch Line - %s') % self.partner_id.name,
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.bonus.batch.line',
            'res_id': self.batch_line_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_view_journal_entries(self):
        """View journal entry from batch line"""
        self.ensure_one()

        if not self.batch_line_move_id:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('No Journal Entry'),
                    'message': _('No journal entry found for this payment line batch.'),
                    'type': 'warning',
                }
            }

        return {
            'name': _('Batch Line Journal Entry - %s') % self.partner_id.name,
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': self.batch_line_move_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_validate_amounts(self):
        """Validate that payment amount is within allowed range"""
        self.ensure_one()

        if not self.batch_line_id:
            raise ValidationError(_('No batch line linked to this payment line.'))

        if self.amount < 0:
            raise ValidationError(_('Payment amount cannot be negative.'))

        if self.amount > self.actual_amount:
            raise ValidationError(_(
                'Payment amount (%.2f) cannot exceed actual amount (%.2f).'
            ) % (self.amount, self.actual_amount))

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Amount Validated'),
                'message': _(
                    'Payment amount is valid. Paying: %.2f, Due: %.2f'
                ) % (self.amount, self.due_amount),
                'type': 'success',
            }
        }

    def action_set_full_amount(self):
        """Set payment amount to full actual amount"""
        self.ensure_one()
        if self.actual_amount:
            self.amount = self.actual_amount
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Amount Updated'),
                    'message': _('Payment amount set to full actual amount: %.2f') % self.actual_amount,
                    'type': 'success',
                }
            }

    def action_clear_due(self):
        """Clear any due amount by setting payment to actual amount"""
        return self.action_set_full_amount()
