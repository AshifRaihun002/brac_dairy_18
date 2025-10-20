# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError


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
        default=10,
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

    # Approval for non-eligible amount
    non_eligible_approved = fields.Boolean(
        string='Approve Non-Eligible Amount',
        default=False,
        help="Approve to add non-eligible amount to paying amount"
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
        help="Sum of all deductions"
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

    @api.depends('farmer_id')
    def _compute_farmer_bonus_stage(self):
        for rec in self:
            if rec.non_eligible_amount != 0 and not rec.non_eligible_approved:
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

    @api.depends('bonus_ids.gross_bonus', 'bonus_ids.net_bonus', 'bonus_ids.absence_deduction',
                 'bonus_ids.unpaid_dues_amount', 'bonus_ids.is_eligible', 'bonus_ids.amount_to_pay')
    def _compute_amounts(self):
        """Compute bonus amount totals"""
        for line in self:
            bonuses = line.bonus_ids
            eligible_bonuses = bonuses.filtered('is_eligible')
            non_eligible_bonuses = bonuses.filtered(lambda b: not b.is_eligible)

            # Calculate totals
            line.total_gross_bonus = sum(bonuses.mapped('gross_bonus'))
            line.total_net_bonus = sum(bonuses.mapped('net_bonus'))

            # Calculate total deductions (absence + unpaid dues)
            absence_deductions = sum(bonuses.mapped('absence_deduction'))
            unpaid_dues = sum(bonuses.mapped('unpaid_dues_amount'))
            line.total_deductions = absence_deductions + unpaid_dues

            # Calculate eligible amount
            line.eligible_amount = sum(eligible_bonuses.mapped('amount_to_pay'))

            # Store original non-eligible amount for validation reference
            original_amount = sum(non_eligible_bonuses.mapped('amount_to_pay'))
            line.original_non_eligible_amount = original_amount

            # Set non_eligible_amount to original if not manually set or if bonuses changed
            if not line.non_eligible_amount or line.non_eligible_amount == 0:
                line.non_eligible_amount = original_amount

    @api.depends('eligible_amount', 'non_eligible_amount', 'non_eligible_approved')
    def _compute_paying_amount(self):
        """Compute paying amount based on eligible and approved non-eligible amounts"""
        for line in self:
            # Always include eligible amount
            paying_amount = line.eligible_amount

            # Add non-eligible amount only if approved
            if line.non_eligible_approved:
                paying_amount += line.non_eligible_amount

            line.paying_amount = paying_amount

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

    def action_approve_non_eligible(self):
        """Approve non-eligible amount for this line"""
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
                if not rec.non_eligible_approved:
                    rec.write({
                        'non_eligible_approved': True,
                    })
                    # paying_amount will be auto-computed by the depends trigger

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
            
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Non-Eligible Amount Rejected'),
                'message': _('Non-eligible amount has been rejected.'),
                'type': 'warning',
            }
        }

    def action_revoke_non_eligible_approval(self):
        """Revoke approval for non-eligible amount"""
        self.ensure_one()
        if self.non_eligible_approved:
            self.write({
                'non_eligible_approved': False,
            })
            # paying_amount will be auto-computed by the depends trigger
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Approval Revoked'),
                    'message': _('Non-eligible amount approval revoked for %s.') % self.farmer_id.name,
                    'type': 'warning',
                }
            }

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
