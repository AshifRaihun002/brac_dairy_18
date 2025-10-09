# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import UserError
from datetime import timedelta


class FarmerBonus(models.Model):
    _name = 'farmer.bonus'
    _description = 'Farmer Bonus'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(string='Sequence', required=True, default='New', readonly=True)
    farmer_id = fields.Many2one('res.partner', string='Farmer', required=True,
                                domain=[('is_farmer', '=', True), ('active_status', '=', 'active')])
    description = fields.Text(string='Description')
    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(string='End Date', required=True)
    payment_date = fields.Date(string='Payment Date')
    chilling_center_id = fields.Many2one(
        'res.company',
        string='Chilling Center',
        related='farmer_id.company_id',
        store=True,
    )

    # Batch Information
    batch_id = fields.Many2one('farmer.bonus.batch', string='Bonus Batch', ondelete='set null',
                               help="Batch from which this bonus was generated")

    # Smart button field
    milk_collection_count = fields.Integer(string='Milk Collections', compute='_compute_milk_collection_count')
    holiday_count = fields.Integer(string='Holidays', compute='_compute_holiday_count')
    unpaid_dues_amount = fields.Monetary(string='Unpaid Dues Amount', compute='_compute_unpaid_dues_amount',
                                         currency_field='currency_id',
                                         help="Total unpaid dues amount for the farmer in the bonus period", store=True)
    
    # Dues Management - Store specific dues used in this bonus calculation
    applied_due_ids = fields.Many2many('farmer.due', 'farmer_bonus_due_rel', 'bonus_id', 'due_id',
                                       string='Applied Dues', readonly=True,
                                       help="Specific dues that were deducted from this bonus")
    
    # Track the actual amount paid to dues from this bonus (for reversal purposes)
    dues_payment_amount = fields.Monetary(string='Dues Payment Amount', default=0.0, readonly=True,
                                          currency_field='currency_id',
                                          help="Actual amount paid to dues from this bonus")

    active = fields.Boolean(string='Active', default=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('approved', 'Approved'),  # State for non-eligible farmers requiring manual approval
        ('posted', 'Posted'),  # Journal entries posted, ready for payment
        ('paid', 'Paid')
    ], string='State', default='draft', tracking=True)

    # bonus calculations
    total_milk_collected = fields.Float(string='Total Milk Collected(L)', compute='_compute_total_milk_collected')
    total_milk_collected_days = fields.Integer(string='Total Milk Collected Days',
                                               compute='_compute_total_milk_collected_days')
    total_holidays = fields.Integer(string='Total Holidays', compute='_compute_total_holidays')
    bonus_per_liter = fields.Float(string='Bonus per Liter', related='chilling_center_id.bonus_amount')

    # New comprehensive bonus calculation fields
    total_days_in_period = fields.Integer(string='Total Days in Period', compute='_compute_total_days_in_period')
    absent_days = fields.Integer(string='Absent Days', compute='_compute_absent_days')
    present_plus_holiday_days = fields.Integer(string='Present + Holiday Days',
                                               compute='_compute_present_plus_holiday_days')

    # Eligibility fields - ALL stored for consistency and performance
    is_eligible = fields.Boolean(string='Eligible for Bonus', compute='_compute_eligibility', store=True)
    eligibility_reason = fields.Text(string='Eligibility Reason', compute='_compute_eligibility', store=True)
    requires_approval = fields.Boolean(string='Requires Approval', compute='_compute_eligibility', store=True)

    # Bonus amount calculations (proper payroll structure)
    gross_bonus = fields.Monetary(string='Gross Bonus Amount', compute='_compute_gross_bonus', store=True)
    absence_deduction = fields.Monetary(string='Absence Deduction', compute='_compute_absence_deduction', store=True)
    pre_due_bonus = fields.Monetary(string='Pre-Due Bonus Amount', compute='_compute_pre_due_bonus', store=True,
                                    help="Bonus amount after absence deductions but before dues deduction")
    dues_deduction = fields.Monetary(string='Dues Deduction', compute='_compute_dues_deduction', store=True,
                                     help="Actual amount deducted for dues from this bonus")
    net_bonus = fields.Monetary(string='Net Bonus Amount', compute='_compute_net_bonus', store=True,
                                help="Final net amount after all deductions")
    amount_to_pay = fields.Monetary(string='Amount to Pay', compute='_compute_amount_to_pay', store=True, 
                                   help="Final amount to pay (same as net_bonus for compatibility)")

    # Previous month comparison
    previous_month_milk_collected = fields.Float(string='Previous Month Milk Collected(L)',
                                                 compute='_compute_previous_month_milk_collected')
    followup_percentage = fields.Float(string='Followup Percentage', compute='_compute_followup_percentage',
                                       help="Percentage of current month milk compared to previous month")

    # Configuration fields (from company settings)
    minimum_procurement_days = fields.Integer(string='Minimum Procurement Days',
                                              related='chilling_center_id.minimum_procurement_days', readonly=True)
    min_followup_percentage = fields.Float(string='Minimum Followup %',
                                           related='chilling_center_id.min_followup_percentage', readonly=True)
    deduction_percentage_on_absence = fields.Float(string='Deduction % on Absence',
                                                   related='chilling_center_id.deduction_percentage_on_absence',
                                                   readonly=True)


    # Currency field for monetary formatting
    currency_id = fields.Many2one('res.currency', string='Currency', related='chilling_center_id.currency_id',
                                  readonly=True)

    # Journal Entry
    move_id = fields.Many2one('account.move', string='Journal Entry', readonly=True, copy=False)

    # farmer related fields
    farmer_code = fields.Char(string='Farmer Code', related='farmer_id.producer_code', readonly=True)
    farmer_address = fields.Text(
        string="Address")

    @api.onchange('farmer_id')
    def _onchange_farmer_id(self):
        if self.farmer_id:
            self.farmer_address = self.farmer_id.contact_address

    farmer_mobile = fields.Char(string='Farmer Mobile', related='farmer_id.mobile', readonly=True)
    farmer_chilling_center_id = fields.Many2one('res.company', string='Farmer Chilling Center',
                                                related='farmer_id.company_id', readonly=True)

    is_approved = fields.Boolean(string="Is Approved", default=False)

    approval_stage_id = fields.Many2one(
        'approval.line',
        string="Approval Stage",
        compute="_compute_farmer_bonus_stage",
        store=True,
        readonly=True,
        help="Current approval stage."
    )
    @api.depends('name', 'chilling_center_id')
    def _compute_farmer_bonus_stage(self):
        for rec in self:
            approval = self.env['approval.line'].search(
                [
                    ('approval_type', '=', 'farmer_bonus'),
                ],
                order="sequence asc",
                limit=1,
            )
            rec.approval_stage_id = approval

    @api.depends('farmer_id', 'start_date', 'end_date')
    def _compute_total_milk_collected(self):
        for record in self:
            if record.farmer_id and record.start_date and record.end_date:
                total = self.env['milk.collection.line'].search([
                    ('partner_id', '=', record.farmer_id.id),
                    ('collection_date', '>=', record.start_date),
                    ('collection_date', '<=', record.end_date),
                    ('state', '=', 'complete')
                ])
                record.total_milk_collected = sum(line.quantity for line in total)
            else:
                record.total_milk_collected = 0.0

    @api.depends('farmer_id', 'start_date', 'end_date')
    def _compute_total_milk_collected_days(self):
        for record in self:
            if record.farmer_id and record.start_date and record.end_date:
                collections = self.env['milk.collection.line'].search([
                    ('partner_id', '=', record.farmer_id.id),
                    ('collection_date', '>=', record.start_date),
                    ('collection_date', '<=', record.end_date),
                    ('state', '=', 'complete')
                ])
                # Count unique collection dates
                unique_dates = set(collections.mapped('collection_date'))
                record.total_milk_collected_days = len(unique_dates)
            else:
                record.total_milk_collected_days = 0

    @api.depends('farmer_id', 'start_date', 'end_date', 'chilling_center_id')
    def _compute_total_holidays(self):
        for record in self:
            if record.start_date and record.end_date and record.chilling_center_id:
                start_datetime = fields.Datetime.from_string(f"{record.start_date} 00:00:00")
                end_datetime = fields.Datetime.from_string(f"{record.end_date} 23:59:59")

                holidays = self.env['farmer.holiday'].search([
                    '|', ('company_id', '=', record.chilling_center_id.id),
                    ('company_id', '=', False),
                    ('date_from', '<=', end_datetime),
                    ('date_to', '>=', start_datetime),
                    ('active', '=', True)
                ])
                total_days = 0
                for holiday in holidays:
                    holiday_start = max(holiday.date_from, start_datetime)
                    holiday_end = min(holiday.date_to, end_datetime)
                    total_days += (holiday_end - holiday_start).days + 1
                record.total_holidays = total_days
            else:
                record.total_holidays = 0

    @api.depends('farmer_id', 'start_date', 'end_date')
    def _compute_previous_month_milk_collected(self):
        for record in self:
            if record.farmer_id and record.start_date:
                start_date = fields.Date.from_string(record.start_date)
                first_day_previous_month = (start_date.replace(day=1) - timedelta(days=1)).replace(day=1)
                last_day_previous_month = start_date.replace(day=1) - timedelta(days=1)

                previous_month_collections = self.env['milk.collection.line'].search([
                    ('partner_id', '=', record.farmer_id.id),
                    ('collection_date', '>=', first_day_previous_month),
                    ('collection_date', '<=', last_day_previous_month),
                    ('state', '=', 'complete')
                ])
                record.previous_month_milk_collected = sum(line.quantity for line in previous_month_collections)
            else:
                record.previous_month_milk_collected = 0.0

    approval_history_ids = fields.One2many(
        'approval.history',
        'farmer_bonus_id',
        # domain=lambda self: [('res_model', '=', 'milk.tanker.requisition')],
        string="Approval History",
        readonly=True
    )

    @api.depends('start_date', 'end_date')
    def _compute_total_days_in_period(self):
        """Compute total days in the bonus period"""
        for record in self:
            if record.start_date and record.end_date:
                record.total_days_in_period = (record.end_date - record.start_date).days + 1
            else:
                record.total_days_in_period = 0

    @api.depends('total_days_in_period', 'total_milk_collected_days', 'total_holidays')
    def _compute_absent_days(self):
        """Compute absent days = Total days - (Collection days + Holiday days)"""
        for record in self:
            record.absent_days = max(0,
                                     record.total_days_in_period - record.total_milk_collected_days - record.total_holidays)

    @api.depends('total_milk_collected_days', 'total_holidays')
    def _compute_present_plus_holiday_days(self):
        """Compute present + holiday days"""
        for record in self:
            record.present_plus_holiday_days = record.total_milk_collected_days + record.total_holidays

    @api.depends('total_milk_collected', 'previous_month_milk_collected')
    def _compute_followup_percentage(self):
        """Compute followup percentage compared to previous month"""
        for record in self:
            if record.previous_month_milk_collected > 0:
                record.followup_percentage = (record.total_milk_collected / record.previous_month_milk_collected) * 100
            else:
                record.followup_percentage = 0.0

    @api.depends('present_plus_holiday_days', 'minimum_procurement_days', 'followup_percentage',
                 'min_followup_percentage', 'farmer_id.create_date', 'start_date')
    def _compute_eligibility(self):
        """Compute bonus eligibility based on procurement days and followup percentage"""
        for record in self:
            reasons = []
            is_eligible = True
            requires_approval = False

            # Check minimum procurement days
            if record.present_plus_holiday_days < record.minimum_procurement_days:
                is_eligible = False
                requires_approval = True
                reasons.append(
                    f"Present + Holiday days ({record.present_plus_holiday_days}) is less than minimum required ({record.minimum_procurement_days})")

            # Check if farmer is newly created (created in the current bonus period)
            is_newly_created_farmer = False
            if record.farmer_id and record.farmer_id.create_date and record.start_date:
                farmer_create_date = record.farmer_id.create_date.date()
                bonus_start_date = fields.Date.from_string(record.start_date)

                # If farmer was created in the current bonus month or after, they are considered newly created
                # Calculate the start of the current bonus month
                current_bonus_month_start = bonus_start_date.replace(day=1)

                if farmer_create_date >= current_bonus_month_start:
                    is_newly_created_farmer = True

            # Check followup percentage only for farmers who are not newly created
            if not is_newly_created_farmer:
                if record.followup_percentage < record.min_followup_percentage:
                    is_eligible = False
                    requires_approval = True
                    reasons.append(
                        f"Followup percentage ({record.followup_percentage:.2f}%) is less than minimum required ({record.min_followup_percentage}%)")
            else:
                # Add note for newly created farmers
                reasons.append("Newly created farmer - followup percentage requirement waived")

            record.is_eligible = is_eligible
            record.requires_approval = requires_approval
            record.eligibility_reason = '\n'.join(reasons) if reasons else "Farmer meets all eligibility criteria"

    @api.depends('bonus_per_liter', 'total_milk_collected')
    def _compute_gross_bonus(self):
        """Compute gross bonus amount"""
        for record in self:
            record.gross_bonus = record.bonus_per_liter * record.total_milk_collected

    @api.depends('gross_bonus', 'absent_days', 'deduction_percentage_on_absence')
    def _compute_absence_deduction(self):
        """Compute absence deduction amount"""
        for record in self:
            if record.absent_days > 0 and record.deduction_percentage_on_absence > 0:
                # Deduct percentage for each absent day
                deduction_rate = (record.deduction_percentage_on_absence / 100) * record.absent_days
                record.absence_deduction = record.gross_bonus * deduction_rate
            else:
                record.absence_deduction = 0.0

    @api.depends('gross_bonus', 'absence_deduction')
    def _compute_pre_due_bonus(self):
        """Compute bonus amount after absence deductions but before dues"""
        for record in self:
            # Ensure pre_due_bonus never goes negative
            record.pre_due_bonus = max(0.0, record.gross_bonus - record.absence_deduction)

    @api.depends('dues_payment_amount')
    def _compute_dues_deduction(self):
        """Compute actual dues deduction (what was actually paid to dues)"""
        for record in self:
            record.dues_deduction = record.dues_payment_amount or 0.0

    @api.depends('pre_due_bonus', 'dues_deduction')
    def _compute_net_bonus(self):
        """Compute true net bonus amount after ALL deductions (including dues)"""
        for record in self:
            # Ensure net_bonus never goes negative - farmers can't owe money from bonus
            record.net_bonus = max(0.0, record.pre_due_bonus - record.dues_deduction)

    @api.depends('net_bonus')
    def _compute_amount_to_pay(self):
        """Amount to pay (same as net_bonus for compatibility)"""
        for record in self:
            # Ensure amount_to_pay never goes negative
            record.amount_to_pay = max(0.0, record.net_bonus)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                # Generate name using the defined sequence
                sequence = self.env['ir.sequence'].next_by_code('farmer.bonus.code') or 'New'
                vals['name'] = sequence

        return super(FarmerBonus, self).create(vals_list)

    def action_confirm(self):
        """Confirm the farmer bonus - eligible bonuses go to approved, non-eligible stay in confirmed"""
        for record in self:
            # Process dues payment if there are any applied dues and pre_due_bonus is positive
            if record.applied_due_ids and record.pre_due_bonus > 0:
                record._process_dues_payment()
            
            if record.is_eligible:
                # Eligible bonuses automatically move to approved state
                record.write({'state': 'approved'})
                # Create journal entry for eligible bonuses
                record._create_journal_entry()
                record._log_approval_history(action_type='confirmed', note="Farmer bonus confirmed and automatically approved (eligible farmer).")
                record.message_post(body="Farmer bonus confirmed and automatically approved (eligible farmer).")
            else:
                # Non-eligible bonuses stay in confirmed state for manual approval
                record.write({'state': 'confirmed'})
                record._log_approval_history(action_type='confirmed', note=f"Farmer bonus confirmed but requires manual approval. Reason: {record.eligibility_reason}")
                record.message_post(body=f"Farmer bonus confirmed but requires manual approval. Reason: {record.eligibility_reason}")

    def _process_dues_payment(self):
        """Process payment of dues from bonus amount"""
        self.ensure_one()
        
        if not self.applied_due_ids:
            return
            
        # Use pre_due_bonus as the available amount to pay dues
        available_for_dues = self.pre_due_bonus if self.pre_due_bonus > 0 else 0.0
        
        if available_for_dues <= 0:
            self.dues_payment_amount = 0.0
            return
            
        remaining_to_pay = available_for_dues
        payment_reference = f"Bonus Payment: {self.name}"
        total_paid_to_dues = 0.0
        
        # Pay dues in order (FIFO - oldest first)
        for due in self.applied_due_ids.sorted('due_date'):
            if remaining_to_pay <= 0:
                break
                
            if due.remaining_amount <= 0:
                continue
                
            # Calculate payment amount for this due
            payment_amount = min(due.remaining_amount, remaining_to_pay)
            
            # Update the due's paid amount
            new_paid_amount = due.paid_amount + payment_amount
            due.write({
                'paid_amount': new_paid_amount,
                'payment_reference': payment_reference,
                'payment_date': fields.Date.today()
            })
            
            remaining_to_pay -= payment_amount
            total_paid_to_dues += payment_amount
            
            # Log the payment
            due.message_post(
                body=f"Partial payment of {payment_amount:.2f} from farmer bonus {self.name}. "
                     f"New paid amount: {new_paid_amount:.2f}, Remaining: {due.remaining_amount:.2f}"
            )
        
        # Store the total amount actually paid to dues
        self.dues_payment_amount = total_paid_to_dues
        
        # Log the overall dues processing
        if total_paid_to_dues > 0:
            self.message_post(
                body=f"Processed dues payment of {total_paid_to_dues:.2f} from pre-due bonus amount of {available_for_dues:.2f}. "
                     f"Applied to {len(self.applied_due_ids)} due record(s). "
                     f"Final net payment to farmer: {available_for_dues - total_paid_to_dues:.2f}"
            )

    def _reverse_dues_payment(self):
        """Reverse dues payments when bonus is reset to draft"""
        self.ensure_one()
        
        if not self.applied_due_ids or self.dues_payment_amount <= 0:
            return
            
        payment_reference = f"Bonus Payment: {self.name}"
        total_to_reverse = self.dues_payment_amount
        remaining_to_reverse = total_to_reverse
        
        # Reverse payments for dues that were paid from this bonus (in reverse order - LIFO)
        for due in self.applied_due_ids.sorted('due_date', reverse=True):
            if remaining_to_reverse <= 0:
                break
                
            # Check if this due was paid from this bonus
            if due.payment_reference == payment_reference and due.paid_amount > 0:
                # Calculate how much to reverse from this due (min of what was paid and what's left to reverse)
                amount_to_reverse = min(due.paid_amount, remaining_to_reverse)
                
                # Update the due's paid amount
                new_paid_amount = due.paid_amount - amount_to_reverse
                due.write({
                    'paid_amount': new_paid_amount,
                    'payment_reference': '' if new_paid_amount == 0 else due.payment_reference,
                    'payment_date': False if new_paid_amount == 0 else due.payment_date
                })
                
                remaining_to_reverse -= amount_to_reverse
                
                due.message_post(
                    body=f"Payment reversed: {amount_to_reverse:.2f} due to bonus {self.name} being reset to draft. "
                         f"New paid amount: {new_paid_amount:.2f}, Remaining: {due.remaining_amount:.2f}"
                )
        
        # Reset the dues payment amount tracking
        self.dues_payment_amount = 0.0
        
        if total_to_reverse > 0:
            self.message_post(
                body=f"Reversed dues payments totaling {total_to_reverse:.2f} due to bonus reset to draft. "
                     f"This amount will be available for deduction in future bonuses."
            )

    def action_approve(self):
        """Manually approve farmer bonus for non-eligible farmers"""
        for rec in self:
            if rec.state != 'confirmed':
                raise UserError("Only confirmed bonuses can be manually approved.")
            if rec.is_eligible:
                raise UserError("Eligible bonuses are automatically approved during confirmation.")

            rec.ensure_one()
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
                # Move to next stage
                rec._log_approval_history(action_type='authorized', stage_id=current_stage.id, to_stage_id=next_stage.id,
                                        note=f"Moved from {current_stage.name} to {next_stage.name}")
                rec.write({
                    'approval_stage_id': next_stage.id,
                    # 'state': 'confirmed'
                })
            else:
                # Final approval - complete the process
                rec._log_approval_history(action_type='authorized', stage_id=current_stage.id,
                                        note=f"Final approval completed from {current_stage.name}")
                rec.write({
                    'is_approved': True,
                    'state': 'approved'
                })
                # Create journal entry for manually approved bonuses
                rec._create_journal_entry()
                rec.message_post(body=f"Farmer bonus manually approved despite eligibility issues: {rec.eligibility_reason}")
            
            # record.write({'state': 'approved'})
            # record.message_post(body=f"Farmer bonus manually approved despite eligibility issues: {record.eligibility_reason}")

    def action_post_journal(self):
        """Post the farmer bonus journal entry and move to posted state"""
        for record in self:
            if record.state != 'approved':
                raise UserError("Only approved bonuses can have their journal entries posted.")
            
            # Post the journal entry if it exists and is in draft state
            if record.move_id and record.move_id.state == 'draft':
                try:
                    record.move_id.action_post()
                    record.message_post(body=f"Journal entry {record.move_id.name} posted successfully.")
                except Exception as e:
                    raise UserError(f"Failed to post journal entry: {str(e)}")
            
            record.write({'state': 'posted'})
            record._log_approval_history(action_type='posted', note="Journal entry posted - bonus ready for payment.")
            record.message_post(body="Journal entry posted and bonus is ready for payment.")
    
    def action_pay(self):
        """Mark the farmer bonus as paid - only for posted bonuses"""
        for record in self:
            if record.state != 'posted':
                raise UserError("Only posted bonuses can be marked as paid.")
            record.write({'state': 'paid', 'payment_date': fields.Date.today()})
            record._log_approval_history(action_type='paid', note="Farmer bonus marked as paid.")
            record.message_post(body="Farmer bonus marked as paid.")

    def action_draft(self):
        """Reset the farmer bonus to draft"""
        for record in self:
            # Reverse any dues payments that were made from this bonus
            if record.applied_due_ids:
                record._reverse_dues_payment()
                
            # Reverse journal entry if exists
            if record.move_id:
                if record.move_id.state == 'posted':
                    # Create a reversal entry
                    reversal = record.move_id._reverse_moves([{
                        'date': fields.Date.today(),
                        'reason': f"Farmer bonus reset to draft: {record.name}"
                    }])
                    if reversal:
                        reversal.action_post()
                        record.message_post(body=f"Journal entry {record.move_id.name} reversed with {reversal.name}")
                else:
                    # If not posted, just cancel/delete it
                    record.move_id.button_cancel()
                    record.move_id.unlink()
                
                record.write({'move_id': False})
            
            record.write({'state': 'draft'})
            record._compute_farmer_bonus_stage()
            record._log_approval_history(action_type='draft', note="Farmer bonus reset to draft.")
            record.message_post(body="Farmer bonus reset to draft. Any dues payments have been reversed.")

    @api.depends('farmer_id', 'start_date', 'end_date')
    def _compute_milk_collection_count(self):
        """Compute the count of milk collection lines for the farmer in the date range"""
        for record in self:
            if record.farmer_id and record.start_date and record.end_date:
                count = self.env['milk.collection.line'].search_count([
                    ('partner_id', '=', record.farmer_id.id),
                    ('collection_date', '>=', record.start_date),
                    ('collection_date', '<=', record.end_date)
                ])
                record.milk_collection_count = count
            else:
                record.milk_collection_count = 0

    @api.depends('farmer_id', 'start_date', 'end_date', 'chilling_center_id')
    def _compute_holiday_count(self):
        """Compute the count of holidays for the farmer in the date range and company"""
        for record in self:
            if record.farmer_id and record.start_date and record.end_date and record.chilling_center_id:
                # Convert dates to datetime for comparison with farmer holiday datetime fields
                start_datetime = fields.Datetime.from_string(f"{record.start_date} 00:00:00")
                end_datetime = fields.Datetime.from_string(f"{record.end_date} 23:59:59")

                count = self.env['farmer.holiday'].search_count([
                    ('|'), ('company_id', '=', record.chilling_center_id.id),
                    ('company_id', '=', False),
                    ('date_from', '<=', end_datetime),
                    ('date_to', '>=', start_datetime),
                    ('state', '=', 'confirm'),
                ])
                record.holiday_count = count
            else:
                record.holiday_count = 0

    @api.depends('farmer_id', 'start_date', 'end_date')
    def _compute_unpaid_dues_amount(self):
        """Compute the sum of unpaid due amounts for the farmer in the date range and store the specific dues"""
        for record in self:
            if record.farmer_id and record.start_date and record.end_date:
                # Search for unpaid dues for this farmer
                dues = self.env['farmer.due'].search([
                    ('farmer_id', '=', record.farmer_id.id),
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
                
                record.unpaid_dues_amount = total_amount
                # Only update applied_due_ids if in draft state to avoid overwriting confirmed bonuses
                if record.state == 'draft':
                    record.applied_due_ids = [(6, 0, applicable_dues.ids)]
            else:
                record.unpaid_dues_amount = 0.0
                if record.state == 'draft':
                    record.applied_due_ids = [(6, 0, [])]


    def action_view_milk_collections(self):
        """Action to view milk collection lines for this farmer in the bonus date range"""
        self.ensure_one()

        domain = [
            ('partner_id', '=', self.farmer_id.id),
            ('collection_date', '>=', self.start_date),
            ('collection_date', '<=', self.end_date),
            ('state', '=', 'complete')
        ]

        return {
            'name': f'Milk Collections - {self.farmer_id.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'milk.collection.line',
            'view_mode': 'list',
            'domain': domain,
            'context': {
                'default_partner_id': self.farmer_id.id,
                'search_default_group_by_date': 1,
                'create': False,
            },
            'target': 'current',
        }

    def action_view_holidays(self):
        """Action to view farmer holidays in the bonus date range and matching company"""
        self.ensure_one()

        # Convert dates to datetime for comparison with farmer holiday datetime fields
        start_datetime = fields.Datetime.from_string(f"{self.start_date} 00:00:00")
        end_datetime = fields.Datetime.from_string(f"{self.end_date} 23:59:59")

        domain = [
            ('|'), ('company_id', '=', self.chilling_center_id.id), ('company_id', '=', False),
            ('date_from', '<=', end_datetime),
            ('date_to', '>=', start_datetime),
            ('active', '=', True)
        ]

        return {
            'name': f'Holidays - {self.farmer_id.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.holiday',
            'view_mode': 'list,form',
            'domain': domain,
            'context': {
                'default_farmer_id': self.farmer_id.id,
                'default_company_id': self.chilling_center_id.id,
                'create': False,
            },
            'target': 'current',
        }

    def action_view_unpaid_dues(self):
        """Action to view unpaid dues for this farmer in the bonus date range"""
        self.ensure_one()

        domain = [
            ('farmer_id', '=', self.farmer_id.id),
            ('due_date', '>=', self.start_date),
            ('due_date', '<=', self.end_date),
            ('state', 'not in', ['paid', 'cancelled']),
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
    
    def _log_approval_history(self, action_type, stage_id=None, to_stage_id=None, note=''):
        history_vals = {
            'res_model': 'farmer.bonus',
            'res_id': self.id,
            'farmer_bonus_id': self.id,
            'stage_id': stage_id if stage_id else self.approval_stage_id.id,
            'to_stage_id': to_stage_id if to_stage_id else self.approval_stage_id.id,
            'user_id': self.env.user.id,
            'action_type': action_type,
            'note': note,
        }
        self.env['approval.history'].create(history_vals)
    
    def _get_bonus_accounts(self):
        """Get the accounts for bonus journal entry from company configuration"""
        company = self.chilling_center_id
        
        # Get Collection Bonus Payable Account from company
        bonus_payable_account = company.collection_bonus_payable_account_id
        if not bonus_payable_account:
            raise UserError("Collection Bonus Payable Account is not configured in company settings.")
        
        # Get Customer Payable Account (usually from farmer partner or default payable)
        customer_payable_account = self.farmer_id.property_account_payable_id
        # if not customer_payable_account:
        #     customer_payable_account = self.env['ir.property']._get('property_account_payable_id', 'res.partner')
        
        if not customer_payable_account:
            raise UserError("Farmer Payable Account is not configured for the farmer or as default.")
        
        return bonus_payable_account, customer_payable_account
    
    def _find_farmer_batch_journal_entry(self):
        """Find existing journal entry for this farmer in the same batch"""
        self.ensure_one()
        
        if not self.batch_id:
            return False
            
        # Look for existing journal entries for the same farmer in the same batch
        domain = [
            ('batch_id', '=', self.batch_id.id),
            ('farmer_id', '=', self.farmer_id.id),
            ('move_id', '!=', False),
            ('id', '!=', self.id)  # Exclude current record
        ]
        
        existing_bonus = self.search(domain, limit=1)
        return existing_bonus.move_id if existing_bonus else False
    
    def _get_journal_entry_reference(self):
        """Get reference for journal entry based on batch or individual bonus"""
        self.ensure_one()
        
        if self.batch_id:
            return f"Farmer Bonus Batch: {self.batch_id.name} - {self.farmer_id.name}"
        else:
            return f"Farmer Bonus: {self.name} - {self.farmer_id.name}"
    
    def _create_journal_entry(self):
        """Create or update journal entry - batch-wise (farmer-wise with bonus lines) or individual standalone"""
        self.ensure_one()
        
        if self.move_id:
            # Journal entry already exists for this bonus
            return self.move_id
        
        if self.amount_to_pay <= 0:
            # No amount to pay, skip journal entry creation
            return False
        
        # Check if this is part of a batch
        if self.batch_id:
            # Batch processing: farmer-wise journal entries with bonus-wise lines
            return self._create_or_update_batch_journal_entry()
        else:
            # Individual processing: standalone journal entries
            return self._create_individual_journal_entry()
    
    def _create_or_update_batch_journal_entry(self):
        """Create or update farmer-wise journal entry with bonus-wise lines for batch processing"""
        self.ensure_one()
        
        # Check if there's already a journal entry for this farmer in the same batch
        existing_move = self._find_farmer_batch_journal_entry()
        
        if existing_move and existing_move.state == 'draft':
            # Add new lines to existing draft journal entry
            return self._add_lines_to_existing_journal_entry(existing_move)
        else:
            # Create new journal entry (either no existing entry or existing is posted)
            return self._create_new_batch_journal_entry()
    
    def _create_individual_journal_entry(self):
        """Create standalone journal entry for individual bonus (no batch)"""
        self.ensure_one()
        
        bonus_payable_account, customer_payable_account = self._get_bonus_accounts()
        journal = self.chilling_center_id.collection_bonus_journal_id
        
        if not journal:
            raise UserError("Please configure the Collection Bonus Journal for the company.")
        
        # Prepare journal entry values
        move_vals = {
            'journal_id': journal.id,
            'date': fields.Date.today(),
            'ref': self._get_journal_entry_reference(),
            'company_id': self.chilling_center_id.id,
            'currency_id': self.currency_id.id,
            'line_ids': [
                # Credit line - Customer Payable Account
                (0, 0, {
                    'name': f"Farmer Bonus - {self.farmer_id.name}",
                    'account_id': customer_payable_account.id,
                    'partner_id': self.farmer_id.id,
                    'debit': 0.0,
                    'credit': self.amount_to_pay,
                    'currency_id': self.currency_id.id,
                }),
                # Debit line - Collection Bonus Payable Account
                (0, 0, {
                    'name': f"Farmer Bonus Payable - {self.farmer_id.name}",
                    'account_id': bonus_payable_account.id,
                    'partner_id': self.farmer_id.id,
                    'debit': self.amount_to_pay,
                    'credit': 0.0,
                    'currency_id': self.currency_id.id,
                }),
            ]
        }
        
        # Create the journal entry in draft state
        move = self.env['account.move'].create(move_vals)
        
        try:
            self.write({'move_id': move.id})
            self.message_post(body=f"Individual journal entry {move.name} created in draft state for bonus amount {self.amount_to_pay} {self.currency_id.symbol}")
            return move
        except Exception as e:
            move.unlink()
            raise UserError(f"Failed to create journal entry: {str(e)}")
    
    def _create_new_batch_journal_entry(self):
        """Create a new journal entry for farmer bonus in batch processing"""
        self.ensure_one()
        
        bonus_payable_account, customer_payable_account = self._get_bonus_accounts()
        journal = self.chilling_center_id.collection_bonus_journal_id
        
        if not journal:
            raise UserError("Please configure the Collection Bonus Journal for the company.")
        
        # Prepare journal entry values with batch-focused naming
        move_vals = {
            'journal_id': journal.id,
            'date': fields.Date.today(),
            'ref': f"Farmer Bonus Batch: {self.batch_id.name}",
            'company_id': self.chilling_center_id.id,
            'currency_id': self.currency_id.id,
            'line_ids': [
                # Credit line - Customer Payable Account
                (0, 0, {
                    'name': f"Farmer Bonus Batch: {self.batch_id.name} - {self.farmer_id.name}",
                    'account_id': customer_payable_account.id,
                    'partner_id': self.farmer_id.id,
                    'debit': 0.0,
                    'credit': self.amount_to_pay,
                    'currency_id': self.currency_id.id,
                }),
                # Debit line - Collection Bonus Payable Account
                (0, 0, {
                    'name': f"Farmer Bonus Batch Payable: {self.batch_id.name} - {self.farmer_id.name}",
                    'account_id': bonus_payable_account.id,
                    'partner_id': self.farmer_id.id,
                    'debit': self.amount_to_pay,
                    'credit': 0.0,
                    'currency_id': self.currency_id.id,
                }),
            ]
        }
        
        # Create the journal entry in draft state
        move = self.env['account.move'].create(move_vals)
        
        # Keep journal entry in draft state
        try:
            self.write({'move_id': move.id})
            self.message_post(body=f"Created new batch journal entry {move.name} in draft state for farmer {self.farmer_id.name} with amount {self.amount_to_pay} {self.currency_id.symbol}")
            return move
        except Exception as e:
            move.unlink()
            raise UserError(f"Failed to create journal entry: {str(e)}")
    
    def _add_lines_to_existing_journal_entry(self, existing_move):
        """Add to existing draft journal entry by updating amounts (consolidating per farmer)"""
        self.ensure_one()
        
        bonus_payable_account, customer_payable_account = self._get_bonus_accounts()
        
        # Find existing lines for this farmer in the journal entry
        existing_credit_line = existing_move.line_ids.filtered(
            lambda line: line.partner_id == self.farmer_id and 
                        line.account_id == customer_payable_account and 
                        line.credit > 0
        )
        existing_debit_line = existing_move.line_ids.filtered(
            lambda line: line.partner_id == self.farmer_id and 
                        line.account_id == bonus_payable_account and 
                        line.debit > 0
        )
        
        if existing_credit_line and existing_debit_line:
            # Update existing lines by adding the new amounts (both at once to maintain balance)
            new_credit_amount = existing_credit_line.credit + self.amount_to_pay
            new_debit_amount = existing_debit_line.debit + self.amount_to_pay
            
            # Update both lines simultaneously to avoid imbalance
            existing_credit_line.with_context(check_move_validity=False).write({
                'credit': new_credit_amount,
                'name': f"Farmer Bonus Batch: {self.batch_id.name} - {self.farmer_id.name}"
            })
            existing_debit_line.with_context(check_move_validity=False).write({
                'debit': new_debit_amount,
                'name': f"Farmer Bonus Batch Payable: {self.batch_id.name} - {self.farmer_id.name}"
            })
            
            # Recompute move balance after both lines are updated
            existing_move._compute_amount()
            
            self.write({'move_id': existing_move.id})
            self.message_post(body=f"Added {self.amount_to_pay} {self.currency_id.symbol} to existing farmer lines in batch journal entry {existing_move.name} (total now: {new_credit_amount} {self.currency_id.symbol})")
            
        else:
            # Create new lines for this farmer (first bonus for this farmer in this batch)
            credit_line_vals = {
                'name': f"Farmer Bonus Batch: {self.batch_id.name} - {self.farmer_id.name}",
                'account_id': customer_payable_account.id,
                'partner_id': self.farmer_id.id,
                'debit': 0.0,
                'credit': self.amount_to_pay,
                'currency_id': self.currency_id.id,
                'move_id': existing_move.id,
            }
            
            debit_line_vals = {
                'name': f"Farmer Bonus Batch Payable: {self.batch_id.name} - {self.farmer_id.name}",
                'account_id': bonus_payable_account.id,
                'partner_id': self.farmer_id.id,
                'debit': self.amount_to_pay,
                'credit': 0.0,
                'currency_id': self.currency_id.id,
                'move_id': existing_move.id,
            }
            
            # Create the lines (both at once to maintain balance)
            with existing_move.line_ids.env.context.update({'check_move_validity': False}):
                self.env['account.move.line'].create([credit_line_vals, debit_line_vals])
            
            # Recompute move balance after lines are created
            existing_move._compute_amount()
            
            self.write({'move_id': existing_move.id})
            self.message_post(body=f"Created new farmer lines in batch journal entry {existing_move.name} for amount {self.amount_to_pay} {self.currency_id.symbol}")
        
        # Update journal entry reference
        existing_move.ref = f"Farmer Bonus Batch: {self.batch_id.name}"
        
        return existing_move

