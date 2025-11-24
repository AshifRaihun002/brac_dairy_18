# -*- coding: utf-8 -*-

import logging
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError

_logger = logging.getLogger(__name__)


class FarmerBonusBatchLine(models.Model):
    """Farmer Bonus Batch Line - Individual farmer line for batch processing"""
    _name = 'farmer.bonus.batch.line'
    _description = 'Farmer Bonus Batch Line'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'batch_id, sequence, id'

    # Basic Information
    batch_id = fields.Many2one(
        'farmer.bonus.batch',
        string='Batch',
        required=True,
        ondelete='cascade',
        index=True
    )

    sequence = fields.Integer(
        string='Sequence',
        default=1,
        help="Sequence for ordering batch lines"
    )

    # Farmer Information
    farmer_id = fields.Many2one(
        'res.partner',
        string='Farmer',
        required=True,
        domain=[('is_farmer', '=', True)],
        help="Farmer receiving the bonus payment"
    )

    farmer_code = fields.Char(
        related='farmer_id.producer_code',
        string='Farmer Code',
    )

    # Chilling Center
    chilling_center_id = fields.Many2one(
        'res.company',
        string='Chilling Center',
        store=True,
        readonly=True,
        compute='_compute_chilling_center'
    )

    @api.depends('farmer_id')
    def _compute_chilling_center(self):
        for rec in self:
            rec.chilling_center_id = rec.farmer_id.company_id if rec.farmer_id and rec.farmer_id.company_id else False

    # Payment Amount - computed field that can be manually edited
    paying_amount = fields.Monetary(
        string='Paying Amount',
        currency_field='currency_id',
        compute='_compute_paying_amount',
        store=True,
        help="Total amount to pay to this farmer (eligible + approved non-eligible). Can be manually adjusted but cannot exceed maximum allowed."
    )

    # Payment Tracking Fields
    paid_amount = fields.Monetary(
        string='Paid Amount',
        currency_field='currency_id',
        default=0.0,
        help="Total amount already paid for this batch line"
    )

    due_amount = fields.Monetary(
        string='Due Amount',
        currency_field='currency_id',
        compute='_compute_due_amount',
        store=True,
        help="Remaining amount to be paid (paying_amount - paid_amount)"
    )

    currency_id = fields.Many2one(
        related='batch_id.currency_id',
        string='Currency',
        readonly=True
    )

    # Related Bonus Records
    bonus_ids = fields.Many2many(
        'farmer.bonus',
        string='Related Bonuses',
        help="Bonus records this line covers"
    )
    
    # All bonuses from the period (for display in non-eligible batches)
    all_period_bonus_ids = fields.Many2many(
        'farmer.bonus',
        'batch_line_all_bonus_rel',
        'line_id',
        'bonus_id',
        string='All Period Bonuses',
        compute='_compute_all_period_bonuses',
        store=False,
        help="All bonuses for this farmer in the batch period (both eligible and non-eligible)"
    )

    # Computed Fields
    bonus_count = fields.Integer(
        string='Number of Bonuses',
        compute='_compute_bonus_info',
        store=True
    )

    eligible_bonus_count = fields.Integer(
        string='Eligible Bonuses',
        compute='_compute_bonus_info',
        store=True
    )

    non_eligible_bonus_count = fields.Integer(
        string='Non-Eligible Bonuses',
        compute='_compute_bonus_info',
        store=True
    )

    bonus_periods = fields.Char(
        string='Bonus Periods',
        compute='_compute_bonus_info',
        store=True,
        help="Summary of bonus periods covered"
    )

    # Eligible Amount (auto-approved)
    eligible_amount = fields.Monetary(
        string='Eligible Amount',
        currency_field='currency_id',
        compute='_compute_amounts',
        store=True,
        help="Sum of eligible bonus amounts (auto-approved)"
    )

    # Original Non-Eligible Amount (computed from bonuses - read-only reference)
    original_non_eligible_amount = fields.Monetary(
        string='Original Non-Eligible Amount',
        currency_field='currency_id',
        compute='_compute_amounts',
        store=True,
        help="Original computed sum of non-eligible bonus amounts (reference for validation)"
    )

    # Non-Eligible Amount (requires approval) - now editable
    non_eligible_amount = fields.Monetary(
        string='Non-Eligible Amount',
        currency_field='currency_id',
        help="Sum of non-eligible bonus amounts (requires manual approval). Can be adjusted but cannot exceed original amount."
    )

    remarks = fields.Char(
        string='Remarks',
        help="Remarks for the non-eligible amount"
    )

    difference_from_net = fields.Monetary(
        string='Difference from Net Amount',
        currency_field='currency_id',
        compute='_compute_difference_from_net',
        store=True,
        readonly=True,
        help="Difference between net bonus amounts - non-eligible amount")

    @api.depends('original_non_eligible_amount', 'non_eligible_amount')
    def _compute_difference_from_net(self):
        """Compute the difference between non-eligible amount and net amount"""
        for line in self:
            line.difference_from_net = line.original_non_eligible_amount - line.non_eligible_amount


    # Approval for non-eligible amount
    non_eligible_approved = fields.Boolean(
        string='Approve Non-Eligible Amount',
        default=False,
        help="Approve to add non-eligible amount to paying amount"
    )
    
    # Flag to check if line has non-eligible bonuses
    has_non_eligible = fields.Boolean(
        string='Has Non-Eligible Bonuses',
        compute='_compute_has_non_eligible',
        store=True,
        help="True if this line contains any non-eligible bonuses"
    )

    # Amount Breakdown
    total_gross_bonus = fields.Monetary(
        string='Total Gross Bonus',
        currency_field='currency_id',
        compute='_compute_amounts',
        store=True,
        help="Sum of gross bonus amounts"
    )

    total_net_bonus = fields.Monetary(
        string='Total Net Bonus',
        currency_field='currency_id',
        compute='_compute_amounts',
        store=True,
        help="Sum of net bonus amounts"
    )

    total_deductions = fields.Monetary(
        string='Total Deductions',
        currency_field='currency_id',
        compute='_compute_amounts',
        store=True,
        help="Sum of all deductions from bonuses in this batch line"
    )
    
    # Period-wide deductions (for non-eligible batches)
    period_total_deductions = fields.Monetary(
        string='Period Total Deductions',
        currency_field='currency_id',
        compute='_compute_period_deductions',
        store=True,
        help="Total deductions for this farmer in the batch period (includes all bonuses, even from other batches)"
    )

    # Farmer Dues Management
    unpaid_dues_amount = fields.Monetary(
        string='Unpaid Dues Amount',
        currency_field='currency_id',
        compute='_compute_unpaid_dues_amount',
        store=True,
        help="Total unpaid dues amount for the farmer"
    )
    
    applied_due_ids = fields.Many2many(
        'farmer.due',
        'farmer_bonus_batch_line_due_rel',
        'batch_line_id',
        'due_id',
        string='Applied Dues',
        readonly=True,
        help="Specific dues that will be deducted from this batch line"
    )
    
    dues_payment_amount = fields.Monetary(
        string='Dues Payment Amount',
        default=0.0,
        readonly=True,
        currency_field='currency_id',
        help="Actual amount paid to dues from this batch line"
    )
    
    dues_deduction = fields.Monetary(
        string='Dues Deduction',
        currency_field='currency_id',
        compute='_compute_dues_deduction',
        store=True,
        help="Amount that will be deducted for dues from eligible amount"
    )

    # State
    state = fields.Selection(
        related='batch_id.state',
        string='Batch Status',
        store=True,
        readonly=True
    )

    # Display Name
    display_name = fields.Char(
        string='Display Name',
        compute='_compute_display_name',
        store=True
    )

    approval_stage_id = fields.Many2one(
        'approval.line',
        string="Approval Stage",
        compute="_compute_farmer_bonus_stage",
        store=True,
        readonly=True,
        help="Current approval stage."
    )
    
    is_final_approval_stage = fields.Boolean(
        string="Is Final Approval Stage",
        compute="_compute_is_final_approval_stage",
        store=False,
        help="True if this line is at the final approval stage"
    )

    @api.depends('farmer_id', 'non_eligible_amount', 'non_eligible_approved')
    def _compute_farmer_bonus_stage(self):
        """Set approval stage when non_eligible_amount > 0 and not yet approved"""
        for rec in self:
            # Set approval stage if there's non-eligible amount that needs approval
            if rec.non_eligible_amount > 0 and not rec.non_eligible_approved:
                approval = self.env['approval.line'].search(
                    [
                        ('approval_type', '=', 'farmer_bonus'),
                    ],
                    order="sequence asc",
                    limit=1,
                )
                rec.approval_stage_id = approval
            else:
                rec.approval_stage_id = False
    
    @api.depends('approval_stage_id')
    def _compute_is_final_approval_stage(self):
        """Check if this line is at the final approval stage"""
        for rec in self:
            if rec.approval_stage_id:
                # Check if there's a next stage
                next_stage = self.env['approval.line'].search([
                    ('approval_type', '=', 'farmer_bonus'),
                    ('sequence', '>', rec.approval_stage_id.sequence)
                ], order='sequence', limit=1)
                rec.is_final_approval_stage = not bool(next_stage)
            else:
                rec.is_final_approval_stage = False

    @api.depends('bonus_ids')
    def _compute_bonus_info(self):
        """Compute bonus count and period information"""
        for line in self:
            bonuses = line.bonus_ids
            line.bonus_count = len(bonuses)
            line.eligible_bonus_count = len(bonuses.filtered('is_eligible'))
            line.non_eligible_bonus_count = len(bonuses.filtered(lambda b: not b.is_eligible))

            if bonuses:
                # Get unique periods
                periods = set()
                for bonus in bonuses:
                    if bonus.start_date:
                        period = bonus.start_date.strftime('%b %Y')
                        periods.add(period)

                # Format periods string
                sorted_periods = sorted(periods)
                if len(sorted_periods) <= 3:
                    line.bonus_periods = ', '.join(sorted_periods)
                else:
                    line.bonus_periods = ', '.join(sorted_periods[:3]) + f' (+{len(sorted_periods) - 3} more)'
            else:
                line.bonus_periods = ''
    
    @api.depends('farmer_id', 'batch_id', 'batch_id.bonus_time_range_id')
    def _compute_period_deductions(self):
        """Compute total deductions for the farmer in the batch period
        This includes deductions from ALL bonuses (even from other batches) in the same period"""
        for line in self:
            if not line.farmer_id or not line.batch_id or not line.batch_id.bonus_time_range_id:
                line.period_total_deductions = 0.0
                continue
            
            time_range = line.batch_id.bonus_time_range_id
            
            # Search for ALL bonuses for this farmer in the period
            # This will include bonuses from other batches (e.g., eligible batch)
            all_period_bonuses = self.env['farmer.bonus'].search([
                ('farmer_id', '=', line.farmer_id.id),
                ('start_date', '>=', time_range.date_start),
                ('end_date', '<=', time_range.date_end),
                ('state', '!=', 'cancelled'),
            ])
            
            # Sum all absence deductions from the period
            line.period_total_deductions = sum(all_period_bonuses.mapped('absence_deduction'))
    
    @api.depends('farmer_id', 'batch_id', 'batch_id.bonus_time_range_id')
    def _compute_all_period_bonuses(self):
        """Fetch all bonuses for this farmer in the batch period for display purposes"""
        for line in self:
            if not line.farmer_id or not line.batch_id or not line.batch_id.bonus_time_range_id:
                line.all_period_bonus_ids = False
                continue
            
            time_range = line.batch_id.bonus_time_range_id
            
            # Search for ALL bonuses for this farmer in the period
            all_bonuses = self.env['farmer.bonus'].search([
                ('farmer_id', '=', line.farmer_id.id),
                ('start_date', '>=', time_range.date_start),
                ('end_date', '<=', time_range.date_end),
                ('state', '!=', 'cancelled'),
            ], order='start_date asc')
            
            line.all_period_bonus_ids = all_bonuses
    
    @api.depends('bonus_ids', 'bonus_ids.is_eligible', 'total_deductions', 'period_total_deductions',
                 'batch_id.generation_type', 'farmer_id')
    def _compute_has_non_eligible(self):
        """Check if line has any non-eligible bonuses or has deductions
        
        For non-eligible batches: ALWAYS mark as having non-eligible if there are period deductions
        For eligible/all batches: Check only current batch bonuses
        """
        for line in self:
            # Line has non-eligible if there are non-eligible bonuses OR if there are deductions
            has_non_eligible_bonuses = any(not bonus.is_eligible for bonus in line.bonus_ids)
            
            # Check for deductions based on batch type
            if line.batch_id.generation_type == 'non_eligible':
                # For non-eligible batches, ALWAYS check period deductions
                # This allows deduction-only lines (no actual non-eligible bonuses) to be approved
                has_deductions = line.period_total_deductions > 0
            else:
                # For eligible/all batches, check only current batch deductions
                has_deductions = line.total_deductions > 0

            line.has_non_eligible = has_non_eligible_bonuses or has_deductions

    @api.depends('bonus_ids.gross_bonus', 'bonus_ids.net_bonus', 'bonus_ids.absence_deduction',
                 'bonus_ids.unpaid_dues_amount', 'bonus_ids.is_eligible', 'bonus_ids.amount_to_pay',
                 'batch_id.generation_type', 'farmer_id', 'period_total_deductions')
    def _compute_amounts(self):
        """Compute bonus amount totals
        
        Logic: 
        - For NON-ELIGIBLE batches:
          * Eligible amount = 0 (eligible bonuses already paid in eligible batch)
          * Non-eligible amount = non-eligible bonuses + period_total_deductions
          * ALWAYS include period_total_deductions even if no non-eligible bonuses
          * This allows deductions to be approved separately for farmers with only eligible bonuses
        - For ELIGIBLE/ALL batches:
          * Eligible amount = sum of eligible bonuses (before dues deduction)
          * Non-eligible amount = non-eligible bonuses + deductions from this batch
        """
        for line in self:
            bonuses = line.bonus_ids
            eligible_bonuses = bonuses.filtered('is_eligible')
            non_eligible_bonuses = bonuses.filtered(lambda b: not b.is_eligible)

            # Calculate totals from bonuses in this batch line
            line.total_gross_bonus = sum(bonuses.mapped('gross_bonus'))
            line.total_net_bonus = sum(bonuses.mapped('net_bonus'))

            # Calculate deductions from bonuses in this batch line only
            absence_deductions = sum(bonuses.mapped('absence_deduction'))
            line.total_deductions = absence_deductions

            # Calculate eligible amount based on batch type
            if line.batch_id.generation_type == 'non_eligible':
                # For non-eligible batches, eligible amount is 0 (already paid in eligible batch)
                line.eligible_amount = 0.0
            else:
                # For eligible/all batches, calculate from eligible bonuses
                line.eligible_amount = sum(eligible_bonuses.mapped('pre_due_bonus'))

            # Calculate non-eligible amount INCLUDING deductions
            base_non_eligible = sum(non_eligible_bonuses.mapped('amount_to_pay'))
            
            # For non-eligible batches: ALWAYS include period deductions
            # This allows farmers with only eligible bonuses to get their deductions back via approval
            # For eligible/all batches: Use only current batch deductions
            if line.batch_id.generation_type == 'non_eligible':
                # ALWAYS include period deductions in non-eligible batches
                # This allows deduction amounts to be approved and disbursed separately
                deductions_to_include = line.period_total_deductions
            else:
                # Use only deductions from current batch line
                deductions_to_include = line.total_deductions

            # Original non-eligible amount = non-eligible bonuses + deductions
            # This is the limit for manual adjustment
            line.original_non_eligible_amount = base_non_eligible + deductions_to_include

            # Set non_eligible_amount to include deductions by default
            # Only set if not manually edited
            if not line.non_eligible_amount or line.non_eligible_amount == 0:
                line.non_eligible_amount = line.original_non_eligible_amount

    @api.depends('farmer_id', 'bonus_ids')
    def _compute_unpaid_dues_amount(self):
        """Compute the sum of unpaid due amounts for the farmer and store the specific dues"""
        for line in self:
            if line.farmer_id and line.bonus_ids:
                # Get date range from bonuses
                start_dates = line.bonus_ids.mapped('start_date')
                end_dates = line.bonus_ids.mapped('end_date')
                
                if start_dates and end_dates:
                    # Search for unpaid dues for this farmer
                    dues = self.env['farmer.due'].search([
                        ('farmer_id', '=', line.farmer_id.id),
                        ('state', 'not in', ['paid', 'cancelled', 'draft']),
                        ('active', '=', True)
                    ], order='due_date asc')
                    
                    # Calculate total amount and store the specific dues used
                    total_amount = 0.0
                    applicable_dues = self.env['farmer.due']
                    
                    for due in dues:
                        if due.remaining_amount > 0:
                            total_amount += due.remaining_amount
                            applicable_dues |= due
                    
                    line.unpaid_dues_amount = total_amount
                    # Always update applied_due_ids (removed state check)
                    line.applied_due_ids = [(6, 0, applicable_dues.ids)]
                else:
                    line.unpaid_dues_amount = 0.0
                    line.applied_due_ids = [(6, 0, [])]
            else:
                line.unpaid_dues_amount = 0.0
                line.applied_due_ids = [(6, 0, [])]

    @api.depends('unpaid_dues_amount', 'eligible_amount', 'non_eligible_amount', 'non_eligible_approved')
    def _compute_dues_deduction(self):
        """Compute the TOTAL dues deduction amount based on available bonus amounts
        This shows the total that will be/has been deducted from this batch line"""
        for line in self:
            # Calculate total available bonus amount
            total_available = line.eligible_amount
            
            # If non-eligible is approved, add it to available amount
            if line.non_eligible_approved:
                total_available += line.non_eligible_amount
            
            # Total deduction is minimum of unpaid dues and total available
            line.dues_deduction = min(line.unpaid_dues_amount, total_available)

    @api.depends('eligible_amount', 'non_eligible_amount', 'non_eligible_approved', 'dues_deduction')
    def _compute_paying_amount(self):
        """Compute paying amount = (eligible + approved non-eligible) - dues deduction"""
        for line in self:
            # Total bonus amount (eligible + approved non-eligible)
            total_bonus = line.eligible_amount
            
            if line.non_eligible_approved:
                total_bonus += line.non_eligible_amount
            
            # Subtract dues deduction
            paying_amount = total_bonus - line.dues_deduction
            
            # Ensure paying amount is not negative
            line.paying_amount = max(paying_amount, 0.0)

    @api.depends('paying_amount', 'paid_amount')
    def _compute_due_amount(self):
        """Compute due amount (paying_amount - paid_amount)"""
        for line in self:
            line.due_amount = line.paying_amount - line.paid_amount

    @api.depends('farmer_id', 'paying_amount', 'currency_id', 'bonus_count')
    def _compute_display_name(self):
        """Compute meaningful display names for batch lines"""
        for record in self:
            if record.farmer_id:
                name = f'{record.farmer_id.name} - {record.paying_amount:,.2f} {record.currency_id.symbol or ""}'
                if record.bonus_count:
                    name += f' ({record.bonus_count} bonuses)'
                record.display_name = name
            else:
                record.display_name = f'Batch Line {record.id}'


    @api.constrains('bonus_ids', 'farmer_id')
    def _check_bonus_farmer_consistency(self):
        """Ensure all bonuses belong to the same farmer"""
        for record in self:
            if record.bonus_ids and record.farmer_id:
                different_farmers = record.bonus_ids.filtered(
                    lambda b: b.farmer_id != record.farmer_id
                )
                if different_farmers:
                    raise ValidationError(_(
                        'All bonuses must belong to the same farmer (%s). '
                        'Found bonuses for different farmers: %s'
                    ) % (
                        record.farmer_id.name,
                        ', '.join(different_farmers.mapped('farmer_id.name'))
                    ))

    @api.constrains('bonus_ids', 'batch_id')
    def _check_bonus_batch_consistency(self):
        """Ensure all bonuses belong to the same batch"""
        for record in self:
            if record.bonus_ids and record.batch_id:
                different_batches = record.bonus_ids.filtered(
                    lambda b: b.batch_id != record.batch_id
                )
                if different_batches:
                    raise ValidationError(_(
                        'All bonuses must belong to the batch (%s). '
                        'Found bonuses from different batches.'
                    ) % record.batch_id.name)

    @api.constrains('non_eligible_amount', 'original_non_eligible_amount')
    def _check_non_eligible_amount_limit(self):
        """Ensure non-eligible amount doesn't exceed original computed amount"""
        for record in self:
            if record.non_eligible_amount < 0:
                raise ValidationError(_(
                    'Non-eligible amount cannot be negative. '
                    'Please enter a value between 0 and %s %s'
                ) % (
                    f'{record.original_non_eligible_amount:,.2f}',
                    record.currency_id.symbol or ''
                ))

            # Check if exceeds original amount (even if original is 0)
            if record.non_eligible_amount > record.original_non_eligible_amount:
                raise ValidationError(_(
                    'Non-eligible amount (%s %s) cannot exceed the original computed amount (%s %s). '
                    'You can reduce the amount but not increase it beyond the original calculation.'
                ) % (
                    f'{record.non_eligible_amount:,.2f}',
                    record.currency_id.symbol or '',
                    f'{record.original_non_eligible_amount:,.2f}',
                    record.currency_id.symbol or ''
                ))

    @api.onchange('non_eligible_amount')
    def _onchange_non_eligible_amount(self):
        """Validate non-eligible amount changes and provide user feedback"""
        if self.non_eligible_amount < 0:
            # Reset to original value
            self.non_eligible_amount = self.original_non_eligible_amount
            return {
                'warning': {
                    'title': _('Invalid Amount'),
                    'message': _('Non-eligible amount cannot be negative. Value has been reset to original amount.')
                }
            }

        # Check if exceeds original amount (even if original is 0)
        if self.non_eligible_amount > self.original_non_eligible_amount:
            # Reset to original value
            self.non_eligible_amount = self.original_non_eligible_amount
            return {
                'warning': {
                    'title': _('Amount Exceeds Limit'),
                    'message': _(
                        'The non-eligible amount cannot exceed the original computed amount (%s %s). '
                        'Value has been reset to the maximum allowed amount.'
                    ) % (
                        f'{self.original_non_eligible_amount:,.2f}',
                        self.currency_id.symbol or ''
                    )
                }
            }
        
        # Trigger approval stage computation when non_eligible_amount changes from 0 to > 0
        # This ensures approval stage is set even when initially there was no non-eligible amount
        if self.non_eligible_amount > 0 and not self.non_eligible_approved:
            # Force recompute approval stage
            self._compute_farmer_bonus_stage()

        # If amount was reduced and approval was granted, provide info (but don't reset)
        if self.non_eligible_approved and self.non_eligible_amount < self.original_non_eligible_amount:
            return {
                'warning': {
                    'title': _('Approval May Need Review'),
                    'message': _(
                        'You have reduced the non-eligible amount from the originally approved amount. '
                        'The approval status will remain, but you may want to review this change.'
                    )
                }
            }

    def action_view_bonuses(self):
        """View related bonus records"""
        self.ensure_one()

        if not self.bonus_ids:
            return {}

        return {
            'name': _('Related Bonuses - %s') % self.farmer_id.name,
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.bonus',
            'domain': [('id', 'in', self.bonus_ids.ids)],
            'view_mode': 'list,form',
            'target': 'current',
            'context': {
                'default_batch_id': self.batch_id.id,
            }
        }

    def action_view_batch_line(self):
        """View detailed form of this batch line"""
        self.ensure_one()

        return {
            'name': _('Farmer Bonus Batch Line - %s') % self.farmer_id.name,
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.bonus.batch.line',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }

    def action_view_unpaid_dues(self):
        """Action to view unpaid dues for this farmer"""
        self.ensure_one()

        domain = [
            ('farmer_id', '=', self.farmer_id.id),
            ('id', 'in', self.applied_due_ids.ids),
            ('state', 'not in', ['cancelled', 'draft']),
            ('active', '=', True)
        ]

        return {
            'name': f'Unpaid Dues - {self.farmer_id.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.due',
            'view_mode': 'list,form',
            'domain': domain,
            'context': {
                'default_farmer_id': self.farmer_id.id,
                'default_chilling_center_id': self.chilling_center_id.id,
                'create': False,
            },
            'target': 'current',
        }

    def _process_dues_payment(self):
        """Process payment of farmer dues - deduct from bonus and update farmer.due records
        This can be called multiple times (eligible, then non-eligible approval)
        It pays the INCREMENTAL amount (dues_deduction - already_paid)"""
        self.ensure_one()
        
        if not self.applied_due_ids:
            _logger.warning(f"Batch line {self.id}: No applied_due_ids found, skipping dues payment")
            return
        
        # Calculate how much MORE we need to pay (total deduction - already paid)
        already_paid = self.dues_payment_amount or 0.0
        total_should_pay = self.dues_deduction
        incremental_payment = total_should_pay - already_paid
        
        _logger.info(f"Batch line {self.id} dues payment: already_paid={already_paid}, "
                    f"total_should_pay={total_should_pay}, incremental={incremental_payment}")
        
        if incremental_payment <= 0:
            _logger.info(f"Batch line {self.id}: No incremental payment needed (incremental={incremental_payment})")
            return  # Nothing more to pay
        
        remaining_to_pay = incremental_payment
        payment_reference = f"Batch Line Payment: {self.batch_id.name} - {self.farmer_id.name}"
        total_paid_this_time = 0.0
        
        # Pay dues in order (FIFO - oldest first)
        # But skip dues that are already fully paid
        for due in self.applied_due_ids.sorted('due_date'):
            if remaining_to_pay <= 0:
                break
            
            if due.remaining_amount <= 0:
                _logger.info(f"Skipping due {due.id} - already fully paid")
                continue  # This due is already fully paid
            
            # Calculate payment for this due
            payment_for_this_due = min(remaining_to_pay, due.remaining_amount)
            
            _logger.info(f"Processing due {due.id} (name={due.name}): "
                        f"due_amount={due.due_amount}, paid_amount={due.paid_amount}, "
                        f"remaining={due.remaining_amount}, payment_to_apply={payment_for_this_due}")
            
            # Update the due record - this should trigger _compute_remaining_amount
            # which will auto-set state='paid' when remaining_amount becomes 0
            old_paid = due.paid_amount
            new_paid_amount = due.paid_amount + payment_for_this_due
            
            _logger.info(f"Writing to due {due.id}: paid_amount {old_paid} -> {new_paid_amount}")
            
            due.write({
                'paid_amount': new_paid_amount,
                'payment_reference': payment_reference
            })
            
            # Force recompute and refresh
            due.invalidate_recordset(['remaining_amount', 'state'])
            due._compute_remaining_amount()
            
            _logger.info(f"After write - due {due.id}: paid_amount={due.paid_amount}, "
                        f"remaining={due.remaining_amount}, state={due.state}")
            
            # Log payment in due's chatter
            due.message_post(
                body=_("Payment of %s %s from farmer bonus batch. Reference: %s. Remaining: %s %s") % (
                    f'{payment_for_this_due:,.2f}',
                    self.currency_id.symbol or '',
                    payment_reference,
                    f'{due.remaining_amount:,.2f}',
                    self.currency_id.symbol or ''
                )
            )
            
            total_paid_this_time += payment_for_this_due
            remaining_to_pay -= payment_for_this_due
        
        # Update the total amount paid to dues (cumulative)
        old_dues_payment = self.dues_payment_amount
        self.dues_payment_amount = already_paid + total_paid_this_time
        
        _logger.info(f"Batch line {self.id} dues_payment_amount updated: "
                    f"{old_dues_payment} -> {self.dues_payment_amount}")
        
        # Log the overall dues processing
        if total_paid_this_time > 0:
            self.message_post(
                body=_("Dues deducted and paid: %s %s to due records. Total dues paid: %s %s. Net payment to farmer: %s %s") % (
                    f'{total_paid_this_time:,.2f}',
                    self.currency_id.symbol or '',
                    f'{self.dues_payment_amount:,.2f}',
                    self.currency_id.symbol or '',
                    f'{self.paying_amount:,.2f}',
                    self.currency_id.symbol or ''
                )
            )

    def _reverse_dues_payment(self):
        """Reverse dues payments when batch line is reset"""
        self.ensure_one()
        
        if not self.applied_due_ids or self.dues_payment_amount <= 0:
            return
            
        payment_reference = f"Batch Line Payment: {self.batch_id.name} - {self.farmer_id.name}"
        total_to_reverse = self.dues_payment_amount
        remaining_to_reverse = total_to_reverse
        
        # Reverse payments for dues that were paid from this batch line (in reverse order - LIFO)
        for due in self.applied_due_ids.sorted('due_date', reverse=True):
            if remaining_to_reverse <= 0:
                break
            
            # Find how much was paid to this due from this batch line
            # We reverse up to the amount that was paid or remaining to reverse
            reversal_amount = min(due.paid_amount, remaining_to_reverse)
            
            if reversal_amount > 0:
                new_paid_amount = due.paid_amount - reversal_amount
                due.write({
                    'paid_amount': new_paid_amount,
                })
                
                # Log reversal in due's chatter
                due.message_post(
                    body=_("Payment reversal of %s %s due to batch line reset. Reference: %s") % (
                        f'{reversal_amount:,.2f}',
                        self.currency_id.symbol or '',
                        payment_reference
                    )
                )
                
                remaining_to_reverse -= reversal_amount
        
        # Reset the dues payment amount tracking
        self.dues_payment_amount = 0.0
        
        if total_to_reverse > 0:
            self.message_post(
                body=_("Dues payment reversed: %s %s reversed from %s due record(s)") % (
                    f'{total_to_reverse:,.2f}',
                    self.currency_id.symbol or '',
                    len(self.applied_due_ids)
                )
            )

    def action_approve_non_eligible(self):
        """Approve non-eligible amount for this line and process dues payment"""
        for rec in self:
            current_stage = rec.approval_stage_id
            if not current_stage:
                raise UserError("No approval stage configured.")

            if rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")

            next_stage = rec.env['approval.line'].search([
                ('approval_type', '=', 'farmer_bonus'),
                ('sequence', '>', current_stage.sequence)
            ], order='sequence', limit=1)

            if next_stage:
                rec.write({
                    'approval_stage_id': next_stage.id,
                })
            else:
                # Final approval
                if not rec.non_eligible_approved:
                    # Store previous dues payment amount before approval
                    previous_dues_payment = rec.dues_payment_amount

                    rec.write({
                        'non_eligible_approved': True,
                    })
                
                    # Process additional dues payment after non-eligible approval
                    # This will pay the INCREMENTAL amount (new total - already paid)
                    if rec.applied_due_ids and rec.dues_deduction > previous_dues_payment:
                        rec._process_dues_payment()

                        # Calculate how much additional was paid
                        additional_paid = rec.dues_payment_amount - previous_dues_payment

                        if additional_paid > 0:
                            rec.message_post(
                                body=_("Non-eligible amount approved. Additional dues of %s %s paid from non-eligible bonus. Total dues paid: %s %s") % (
                                    f'{additional_paid:,.2f}',
                                    rec.currency_id.symbol or '',
                                    f'{rec.dues_payment_amount:,.2f}',
                                    rec.currency_id.symbol or ''
                                )
                            )

    def action_reject_non_eligible(self):
        """Reject non-eligible amount - sets approval_stage_id to False"""
        for rec in self:
            rec.write({
                'approval_stage_id': False,
            })
            
            # Post message in chatter
            rec.message_post(
                body=_("Non-eligible amount rejected by %s. Approval stage cleared.") % self.env.user.name,
                message_type='notification'
            )

    def action_revoke_non_eligible_approval(self):
        """Revoke approval for non-eligible amount and reverse dues payment"""
        self.ensure_one()
        if self.non_eligible_approved:
            # Reverse dues payment if any
            if self.applied_due_ids and self.dues_payment_amount > 0:
                self._reverse_dues_payment()
            
            self.write({
                'non_eligible_approved': False,
            })
            # paying_amount will be auto-computed by the depends trigger
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Approval Revoked'),
                    'message': _('Non-eligible amount approval revoked for %s. Dues payment reversed.') % self.farmer_id.name,
                    'type': 'warning',
                }
            }

    def action_reset_to_draft(self):
        """Reset batch line to draft state and reverse dues payment"""
        self.ensure_one()
        
        # Reverse dues payment if any
        if self.applied_due_ids and self.dues_payment_amount > 0:
            self._reverse_dues_payment()
        
        # Reset approval state
        self.write({
            'non_eligible_approved': False,
            'approval_stage_id': False,
        })
        
        self.message_post(
            body=_("Batch line reset to draft by %s. All dues payments reversed.") % self.env.user.name
        )
    
    def action_confirm_eligible(self):
        """Confirm eligible bonuses and process dues deduction from eligible amount
        This should be called when batch is confirmed for eligible bonuses"""
        self.ensure_one()
        
        # Process dues payment for eligible amount
        # This will deduct from eligible amount and update farmer.due records
        if self.applied_due_ids and self.eligible_amount > 0:
            # Calculate how much to pay from eligible only
            amount_from_eligible = min(self.unpaid_dues_amount, self.eligible_amount)
            if amount_from_eligible > 0:
                self._process_dues_payment()
                self.message_post(
                    body=_("Eligible bonuses confirmed. Dues of %s %s deducted from eligible amount.") % (
                        f'{amount_from_eligible:,.2f}',
                        self.currency_id.symbol or ''
                    )
                )

    def toggle_non_eligible_approval(self):
        """Toggle non-eligible approval"""
        self.ensure_one()
        self.write({'non_eligible_approved': not self.non_eligible_approved})

    # Journal Entry Management
    move_id = fields.Many2one(
        'account.move',
        string='Journal Entry',
        readonly=True,
        help="Journal entry created for this batch line payment"
    )

    def _get_bonus_accounts(self):
        """Get the accounts for bonus journal entry from company configuration"""
        self.ensure_one()
        company = self.chilling_center_id

        # Get Collection Bonus Payable Account from company
        bonus_payable_account = company.collection_bonus_payable_account_id
        if not bonus_payable_account:
            raise UserError(_("Collection Bonus Payable Account is not configured in company settings."))

        # Get Customer Payable Account (usually from farmer partner or default payable)
        customer_payable_account = self.farmer_id.property_account_payable_id

        if not customer_payable_account:
            raise UserError(_("Farmer Payable Account is not configured for the farmer or as default."))

        return bonus_payable_account, customer_payable_account

    def action_create_journal_entry(self):
        """Create journal entry for this batch line"""
        self.ensure_one()

        if self.move_id:
            raise UserError(_("Journal entry already exists for this batch line."))

        if self.paying_amount <= 0:
            raise UserError(_("Cannot create journal entry with zero or negative paying amount."))

        # Get accounting configuration
        bonus_payable_account, customer_payable_account = self._get_bonus_accounts()
        journal = self.chilling_center_id.collection_bonus_journal_id

        if not journal:
            raise UserError(_("Please configure the Collection Bonus Journal for the company."))

        # Prepare journal entry values - SAME ACCOUNTING TREATMENT AS FARMER BONUS
        move_vals = {
            'journal_id': journal.id,
            'date': fields.Date.today(),
            'ref': f"Farmer Bonus Batch: {self.batch_id.display_name}",
            'company_id': self.chilling_center_id.id,
            'currency_id': self.currency_id.id,
            'line_ids': [
                # Credit line - Customer Payable Account (Farmer's account)
                (0, 0, {
                    'name': f"Farmer Bonus - {self.farmer_id.name}",
                    'account_id': customer_payable_account.id,
                    'partner_id': self.farmer_id.id,
                    'debit': 0.0,
                    'credit': self.paying_amount,
                    'currency_id': self.currency_id.id,
                }),
                # Debit line - Collection Bonus Payable Account
                (0, 0, {
                    'name': f"Farmer Bonus Payable - {self.farmer_id.name}",
                    'account_id': bonus_payable_account.id,
                    'partner_id': self.farmer_id.id,
                    'debit': self.paying_amount,
                    'credit': 0.0,
                    'currency_id': self.currency_id.id,
                }),
            ]
        }

        # Create the journal entry
        move = self.env['account.move'].create(move_vals)

        try:
            self.write({'move_id': move.id})

            # Post message in chatter
            self.message_post(
                body=_("Journal entry %s created for payment amount %s %s") % (
                    move.name,
                    f'{self.paying_amount:,.2f}',
                    self.currency_id.symbol
                )
            )

            return move
        except Exception as e:
            move.unlink()
            raise UserError(_("Failed to create journal entry: %s") % str(e))

    def action_post_journal_entry(self):
        """Post the journal entry for this batch line"""
        self.ensure_one()

        if not self.move_id:
            raise UserError(_("No journal entry found. Please create journal entry first."))

        if self.move_id.state == 'posted':
            return True  # Already posted, no error

        try:
            self.move_id.action_post()

            # Post message in chatter
            self.message_post(
                body=_("Journal entry %s posted successfully.") % self.move_id.name
            )

            return True
        except Exception as e:
            raise UserError(_("Failed to post journal entry: %s") % str(e))

    def action_view_journal_entry(self):
        """View the journal entry for this batch line"""
        self.ensure_one()

        if not self.move_id:
            raise UserError(_("No journal entry found for this batch line."))

        return {
            'name': _('Journal Entry - %s') % self.farmer_id.name,
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': self.move_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def update_paid_amount(self, amount_paid):
        """Update the paid amount for this batch line after payment is processed"""
        self.ensure_one()
        
        if amount_paid < 0:
            raise ValidationError(_('Amount paid cannot be negative.'))
        
        new_paid_amount = self.paid_amount + amount_paid
        
        if new_paid_amount > self.paying_amount:
            raise ValidationError(_(
                'Total paid amount (%s %s) cannot exceed paying amount (%s %s).'
            ) % (
                f'{new_paid_amount:,.2f}',
                self.currency_id.symbol or '',
                f'{self.paying_amount:,.2f}',
                self.currency_id.symbol or ''
            ))
        
        self.write({'paid_amount': new_paid_amount})
        
        # Post message in chatter
        self.message_post(
            body=_("Payment of %s %s recorded. Total paid: %s %s, Due: %s %s") % (
                f'{amount_paid:,.2f}',
                self.currency_id.symbol or '',
                f'{self.paid_amount:,.2f}',
                self.currency_id.symbol or '',
                f'{self.due_amount:,.2f}',
                self.currency_id.symbol or ''
            )
        )
