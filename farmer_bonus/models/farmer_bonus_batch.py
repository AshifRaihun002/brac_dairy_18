# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import calendar
import logging

_logger = logging.getLogger(__name__)


class FarmerBonusBatch(models.Model):
    """Farmer Bonus Batch for generating bonuses for multiple farmers across selected time ranges"""
    _name = 'farmer.bonus.batch'
    _description = 'Farmer Bonus Batch'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'
    _rec_name = 'display_name'

    # Basic Information
    name = fields.Char(string='Batch Name', readonly=True, tracking=True, default='New')
    display_name = fields.Char(string='Display Name', compute='_compute_display_name', store=True)
    
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('farmer.bonus.batch') or 'New'
        return super(FarmerBonusBatch, self).create(vals_list)
    
    # Time Range Selection
    bonus_time_range_id = fields.Many2one('bonus.time.range', string='Bonus Time Range', 
                                         required=True, tracking=True)
    
    # Batch Generation Type
    generation_type = fields.Selection([
        ('all', 'All Bonuses (Eligible + Non-Eligible)'),
        ('eligible', 'Eligible Bonuses Only'),
        ('non_eligible', 'Non-Eligible Bonuses Only')
    ], string='Generation Type', default='all', required=True, tracking=True,
       help="Select which type of bonuses to generate in this batch")
    
    # Company/Chilling Center Selection
    chilling_center_ids = fields.Many2many('res.company', string='Chilling Centers',
                                          help="Select chilling centers to generate bonuses for")
    
    # Batch Processing Information
    state = fields.Selection([
        ('draft', 'Draft'),
        ('processing', 'Processing'),
        ('confirmed', 'Confirmed'),
        ('posted', 'Posted'),  # Approved bonuses have been posted
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True, required=True)
    
    # Statistics and Smart Buttons
    total_farmers = fields.Integer(string='Total Farmers', compute='_compute_statistics', store=True)
    eligible_bonus_count = fields.Integer(string='Eligible Bonuses', compute='_compute_statistics', store=True)
    non_eligible_bonus_count = fields.Integer(string='Non-Eligible Bonuses', compute='_compute_statistics', store=True)
    confirmed_bonus_count = fields.Integer(string='Confirmed Bonuses', compute='_compute_statistics', store=True)
    approved_bonus_count = fields.Integer(string='Approved Bonuses', compute='_compute_statistics', store=True)
    posted_bonus_count = fields.Integer(string='Posted Bonuses', compute='_compute_statistics', store=True)
    paid_bonus_count = fields.Integer(string='Paid Bonuses', compute='_compute_statistics', store=True)
    
    # Amount Totals - Net Bonus (with deductions)
    total_bonus_amount = fields.Monetary(string='Total Net Bonus Amount', compute='_compute_statistics', 
                                        store=True, currency_field='currency_id')
    
    # Amount Totals - Gross Bonus (without deductions)
    total_gross_bonus_amount = fields.Monetary(string='Total Gross Bonus Amount', compute='_compute_statistics', 
                                              store=True, currency_field='currency_id')
    
    # Amount Totals - Amount to Pay (actual payment)
    total_amount_to_pay = fields.Monetary(string='Total Amount to Pay', compute='_compute_statistics', 
                                         store=True, currency_field='currency_id')
    
    # Journal Entries Count
    journal_entries_count = fields.Integer(string='Journal Entries', compute='_compute_statistics', store=True)
    
    # Batch Lines Count
    batch_line_count = fields.Integer(string='Batch Lines', compute='_compute_statistics', store=True)
    
    # Processing Information
    processed_date = fields.Datetime(string='Processed Date', readonly=True)
    processed_by = fields.Many2one('res.users', string='Processed By', readonly=True)
    
    # Generated Bonuses
    bonus_ids = fields.One2many('farmer.bonus', 'batch_id', string='Generated Bonuses')
    
    # Batch Lines (for payment processing)
    batch_line_ids = fields.One2many('farmer.bonus.batch.line', 'batch_id', string='Batch Lines')
    
    # Company-wise Summary
    company_summary_ids = fields.One2many('farmer.bonus.batch.summary', 'batch_id', 
                                         string='Company-wise Summary', 
                                         compute='_compute_company_summary', store=True)
    
    # Company and Currency
    company_id = fields.Many2one('res.company', string='Company', 
                                default=lambda self: self.env.company, tracking=True)
    currency_id = fields.Many2one('res.currency', string='Currency', 
                                 related='company_id.currency_id', readonly=True)
    
    # Description and Notes
    description = fields.Text(string='Description')
    processing_notes = fields.Text(string='Processing Notes', readonly=True)
    
    # Active flag
    active = fields.Boolean(string='Active', default=True)
    
    # Batch Approval Stage
    batch_approval_stage_id = fields.Many2one(
        'approval.line',
        string="Batch Approval Stage",
        help="Current approval stage for batch-level approval of non-eligible amounts"
    )
    
    # Pending approval count
    pending_approval_count = fields.Integer(
        string='Pending Approvals',
        compute='_compute_pending_approval_count',
        store=True,
        help="Number of batch lines pending approval at current stage"
    )
    
    # All lines approved flag
    all_non_eligible_approved = fields.Boolean(
        string='All Non-Eligible Approved',
        compute='_compute_all_non_eligible_approved',
        store=True,
        help="True if all batch lines with non-eligible amounts are fully approved"
    )
    
    # Flag to check if batch has non-eligible bonuses
    has_non_eligible = fields.Boolean(
        string='Has Non-Eligible Bonuses',
        compute='_compute_has_non_eligible',
        store=True,
        help="True if batch contains any non-eligible bonuses"
    )

    @api.depends('name', 'bonus_time_range_id', 'state')
    def _compute_display_name(self):
        """Compute display name"""
        for record in self:
            if record.bonus_time_range_id:
                record.display_name = f"{record.name} ({record.bonus_time_range_id.display_name})"
            else:
                record.display_name = record.name or 'New Batch'
    
    @api.depends('batch_line_ids.approval_stage_id', 'batch_line_ids.non_eligible_amount', 'batch_approval_stage_id')
    def _compute_pending_approval_count(self):
        """Compute number of batch lines pending approval at current stage"""
        for record in self:
            if record.batch_approval_stage_id:
                # Count lines that:
                # 1. Have non-eligible amount > 0
                # 2. Are at the same approval stage as batch
                # 3. Are not rejected (approval_stage_id is not False)
                pending_lines = record.batch_line_ids.filtered(
                    lambda l: l.approval_stage_id and 
                             l.approval_stage_id.id == record.batch_approval_stage_id.id and
                             l.non_eligible_amount > 0
                )
                record.pending_approval_count = len(pending_lines)
            else:
                record.pending_approval_count = 0
    
    @api.depends('batch_line_ids.non_eligible_amount', 'batch_line_ids.non_eligible_approved', 'batch_line_ids.approval_stage_id')
    def _compute_all_non_eligible_approved(self):
        """Check if there are any lines still pending approval (not finally approved and not rejected)"""
        for record in self:
            # Get lines that need approval (have non_eligible_amount > 0)
            lines_with_non_eligible = record.batch_line_ids.filtered(lambda l: l.non_eligible_amount > 0)
            
            if not lines_with_non_eligible:
                # No lines with non-eligible amounts
                record.all_non_eligible_approved = True
            else:
                # Find lines that are still pending (not finally approved AND not rejected)
                pending_lines = lines_with_non_eligible.filtered(
                    lambda l: not l.non_eligible_approved and l.approval_stage_id
                )
                
                # Hide buttons only if NO pending lines exist (all are either approved or rejected)
                record.all_non_eligible_approved = len(pending_lines) == 0
    
    @api.depends('bonus_ids', 'bonus_ids.is_eligible')
    def _compute_has_non_eligible(self):
        """Check if batch has any non-eligible bonuses"""
        for record in self:
            record.has_non_eligible = any(not bonus.is_eligible for bonus in record.bonus_ids)

    @api.depends('bonus_ids', 'bonus_ids.is_eligible', 'bonus_ids.net_bonus', 'bonus_ids.gross_bonus', 'bonus_ids.amount_to_pay', 'bonus_ids.state', 'batch_line_ids.move_id')
    def _compute_statistics(self):
        """Compute batch statistics"""
        for record in self:
            bonuses = record.bonus_ids
            record.total_farmers = len(bonuses.mapped('farmer_id'))
            record.eligible_bonus_count = len(bonuses.filtered('is_eligible'))
            record.non_eligible_bonus_count = len(bonuses.filtered(lambda b: not b.is_eligible))
            record.confirmed_bonus_count = len(bonuses.filtered(lambda b: b.state == 'confirmed'))
            record.approved_bonus_count = len(bonuses.filtered(lambda b: b.state == 'approved'))
            record.posted_bonus_count = len(bonuses.filtered(lambda b: b.state == 'posted'))
            record.paid_bonus_count = len(bonuses.filtered(lambda b: b.state == 'paid'))
            
            # Calculate amount totals
            record.total_bonus_amount = sum(bonuses.mapped('net_bonus'))
            record.total_gross_bonus_amount = sum(bonuses.mapped('gross_bonus'))
            record.total_amount_to_pay = sum(bonuses.mapped('amount_to_pay'))
            
            # Calculate journal entries count from batch lines (not individual bonuses)
            journal_entries = record.batch_line_ids.mapped('move_id').filtered(lambda m: m and m.id)
            record.journal_entries_count = len(journal_entries)
            
            # Calculate batch lines count
            record.batch_line_count = len(record.batch_line_ids)

    @api.depends('bonus_ids', 'bonus_ids.chilling_center_id', 'bonus_ids.net_bonus', 'bonus_ids.gross_bonus', 'bonus_ids.amount_to_pay', 'bonus_ids.is_eligible')
    def _compute_company_summary(self):
        """Compute company-wise bonus summary"""
        for batch in self:
            # Delete existing summary lines
            batch.company_summary_ids.unlink()
            
            if not batch.bonus_ids:
                continue
                
            # Group bonuses by company
            company_data = {}
            for bonus in batch.bonus_ids:
                company = bonus.chilling_center_id
                if company.id not in company_data:
                    company_data[company.id] = {
                        'company_id': company.id,
                        'batch_id': batch.id,
                        'total_farmers': set(),  # Use set to track unique farmers
                        'total_bonuses': 0,
                        'eligible_bonuses': 0,
                        'non_eligible_bonuses': 0,
                        # Net bonus amounts (existing)
                        'total_bonus_amount': 0,
                        'eligible_bonus_amount': 0,
                        'non_eligible_bonus_amount': 0,
                        # Gross bonus amounts (new)
                        'total_gross_amount': 0,
                        'eligible_gross_amount': 0,
                        'non_eligible_gross_amount': 0,
                        # Amount to pay (new)
                        'total_amount_to_pay': 0,
                        'eligible_amount_to_pay': 0,
                        'non_eligible_amount_to_pay': 0,
                    }
                
                data = company_data[company.id]
                data['total_bonuses'] += 1
                data['total_farmers'].add(bonus.farmer_id.id)  # Add farmer to set
                
                # Calculate all three amount types
                data['total_bonus_amount'] += bonus.net_bonus
                data['total_gross_amount'] += bonus.gross_bonus
                data['total_amount_to_pay'] += bonus.amount_to_pay
                
                if bonus.is_eligible:
                    data['eligible_bonuses'] += 1
                    data['eligible_bonus_amount'] += bonus.net_bonus
                    data['eligible_gross_amount'] += bonus.gross_bonus
                    data['eligible_amount_to_pay'] += bonus.amount_to_pay
                else:
                    data['non_eligible_bonuses'] += 1
                    data['non_eligible_bonus_amount'] += bonus.net_bonus
                    data['non_eligible_gross_amount'] += bonus.gross_bonus
                    data['non_eligible_amount_to_pay'] += bonus.amount_to_pay
            
            # Create summary records
            summary_vals = []
            for company_id, data in company_data.items():
                vals = {
                    'company_id': company_id,
                    'batch_id': batch.id,
                    'total_farmers': len(data['total_farmers']),  # Convert set to count
                    'total_bonuses': data['total_bonuses'],
                    'eligible_bonuses': data['eligible_bonuses'],
                    'non_eligible_bonuses': data['non_eligible_bonuses'],
                    # Net bonus amounts
                    'total_bonus_amount': data['total_bonus_amount'],
                    'eligible_bonus_amount': data['eligible_bonus_amount'],
                    'non_eligible_bonus_amount': data['non_eligible_bonus_amount'],
                    # Gross bonus amounts
                    'total_gross_amount': data['total_gross_amount'],
                    'eligible_gross_amount': data['eligible_gross_amount'],
                    'non_eligible_gross_amount': data['non_eligible_gross_amount'],
                    # Amount to pay
                    'total_amount_to_pay': data['total_amount_to_pay'],
                    'eligible_amount_to_pay': data['eligible_amount_to_pay'],
                    'non_eligible_amount_to_pay': data['non_eligible_amount_to_pay'],
                }
                summary_vals.append(vals)
            
            if summary_vals:
                self.env['farmer.bonus.batch.summary'].create(summary_vals)

    @api.constrains('chilling_center_ids')
    def _check_chilling_centers(self):
        """Validate that at least one chilling center is selected"""
        for record in self:
            if not record.chilling_center_ids:
                raise ValidationError(_("At least one chilling center must be selected."))

    def action_process_batch(self):
        """Process the batch and generate farmer bonuses"""
        self.ensure_one()
        
        if self.state != 'draft':
            raise UserError(_("Only draft batches can be processed."))
        
        if not self.bonus_time_range_id:
            raise UserError(_("Please select a bonus time range."))
        
        if not self.chilling_center_ids:
            raise UserError(_("Please select at least one chilling center."))
        
        # Set state to processing
        self.write({
            'state': 'processing',
            'processed_date': fields.Datetime.now(),
            'processed_by': self.env.user.id
        })
        
        try:
            # Generate monthly periods from the time range
            monthly_periods = self._generate_monthly_periods()
            
            # Get active farmers from selected chilling centers
            farmers = self._get_active_farmers()
            
            # OPTIMIZATION: Get all farmers with collections in the entire batch period in one query
            farmers_with_collections = self._get_farmers_with_collections_optimized(monthly_periods)

            processing_notes = []
            total_bonuses_created = 0
            farmers_with_collections_count = 0
            farmers_skipped = 0
            eligible_bonuses_created = 0
            non_eligible_bonuses_created = 0

            # Generate bonuses for each farmer and each month
            for farmer in farmers:
                farmer_bonuses_created = 0
                farmer_has_any_collection = False
                farmer_bonuses_skipped = 0

                for period_start, period_end, period_name in monthly_periods:
                    # Check if farmer has collections in this period using pre-fetched data
                    period_key = f"{farmer.id}_{period_start}_{period_end}"

                    if period_key in farmers_with_collections:
                        # Check if a bonus already exists for this farmer and date range (excluding cancelled)
                        existing_bonus = self.env['farmer.bonus'].search([
                            ('farmer_id', '=', farmer.id),
                            ('start_date', '=', period_start),
                            ('end_date', '=', period_end),
                            ('state', '!=', 'cancelled')
                        ], limit=1)
                        
                        if existing_bonus:
                            # Skip if bonus already exists (not cancelled)
                            farmer_bonuses_skipped += 1
                            processing_notes.append(f"Skipped {farmer.name} for {period_name} - bonus already exists ({existing_bonus.name}, state: {existing_bonus.state})")
                            continue
                        
                        bonus_data = {
                            'farmer_id': farmer.id,
                            'start_date': period_start,
                            'end_date': period_end,
                            'chilling_center_id': farmer.company_id.id,
                            'batch_id': self.id,
                            'description': f"Auto-generated from batch {self.name} for {period_name}",
                        }

                        bonus = self.env['farmer.bonus'].create(bonus_data)
                        
                        # Filter based on generation type
                        should_keep = False
                        if self.generation_type == 'all':
                            should_keep = True
                        elif self.generation_type == 'eligible' and bonus.is_eligible:
                            should_keep = True
                            eligible_bonuses_created += 1
                        elif self.generation_type == 'non_eligible' and not bonus.is_eligible:
                            should_keep = True
                            non_eligible_bonuses_created += 1
                        
                        if should_keep:
                            if self.generation_type == 'all':
                                if bonus.is_eligible:
                                    eligible_bonuses_created += 1
                                else:
                                    non_eligible_bonuses_created += 1
                            farmer_bonuses_created += 1
                            total_bonuses_created += 1
                            farmer_has_any_collection = True
                        else:
                            # Delete bonus if it doesn't match filter
                            bonus.unlink()
                            farmer_bonuses_skipped += 1

                # Track farmers with and without collections
                if farmer_has_any_collection:
                    farmers_with_collections_count += 1
                    if farmer_bonuses_created > 0:
                        processing_notes.append(f"Generated {farmer_bonuses_created} bonuses for {farmer.name}")
                    if farmer_bonuses_skipped > 0:
                        processing_notes.append(f"  ({farmer_bonuses_skipped} bonuses skipped - already exist or filtered by generation type)")
                else:
                    farmers_skipped += 1
                    if farmer_bonuses_skipped == 0:
                        processing_notes.append(f"Skipped {farmer.name} (no collections in any period)")
                    else:
                        processing_notes.append(f"Skipped {farmer.name} ({farmer_bonuses_skipped} bonuses already exist or filtered, no new collections)")

            # Update processing notes and move to confirmed state
            final_notes = f"Batch processed successfully.\n"
            final_notes += f"Generation Type: {dict(self._fields['generation_type'].selection).get(self.generation_type)}\n"
            final_notes += f"Total bonuses created: {total_bonuses_created}\n"
            final_notes += f"  - Eligible bonuses: {eligible_bonuses_created}\n"
            final_notes += f"  - Non-eligible bonuses: {non_eligible_bonuses_created}\n"
            final_notes += f"Monthly periods: {len(monthly_periods)}\n"
            final_notes += f"Total farmers processed: {len(farmers)}\n"
            final_notes += f"Farmers with collections: {farmers_with_collections_count}\n"
            final_notes += f"Farmers skipped (no collections): {farmers_skipped}\n\n"
            final_notes += "\n".join(processing_notes)
            
            self.write({
                'state': 'processing',
                'processing_notes': final_notes
            })
            
            # Post message in chatter
            generation_type_label = dict(self._fields['generation_type'].selection).get(self.generation_type)
            self.message_post(
                body=f"Batch processing completed ({generation_type_label}). Generated {total_bonuses_created} bonuses ({eligible_bonuses_created} eligible, {non_eligible_bonuses_created} non-eligible) for {farmers_with_collections_count} farmers (out of {len(farmers)} total farmers) across {len(monthly_periods)} monthly periods. {farmers_skipped} farmers were skipped due to no collections. All bonuses created in draft state.",
                message_type='notification'
            )
            
        except Exception as e:
            # Rollback and set error state
            self.write({
                'state': 'draft',
                'processing_notes': f"Error during processing: {str(e)}"
            })
            raise UserError(_("Error processing batch: %s") % str(e))

    def action_confirm_all_bonuses(self):
        """Confirm all bonuses in this batch - eligible go to approved, non-eligible go to confirmed"""
        self.ensure_one()
        
        if self.state != 'processing':
            raise UserError(_("Only processing batches can have their bonuses confirmed."))
        
        # Get all bonuses in draft state
        draft_bonuses = self.bonus_ids.filtered(lambda b: b.state == 'draft')
        
        if not draft_bonuses:
            raise UserError(_("No bonuses found in draft state to process."))
        
        # Separate eligible and non-eligible bonuses
        eligible_bonuses = draft_bonuses.filtered('is_eligible')
        non_eligible_bonuses = draft_bonuses.filtered(lambda b: not b.is_eligible)
        
        # Process eligible bonuses using action_confirm (creates journal entries automatically)
        for bonus in eligible_bonuses:
            bonus.action_confirm()  # This will move to approved and create journal entry
        
        # Process non-eligible bonuses using action_confirm (moves to confirmed state)
        for bonus in non_eligible_bonuses:
            bonus.action_confirm()  # This will move to confirmed state for manual approval
        
        # Generate batch lines for payment processing
        self._generate_batch_lines()
        
        # Move batch to confirmed state
        self.write({'state': 'confirmed'})
        
        # Post message in chatter
        message_parts = []
        if eligible_bonuses:
            message_parts.append(f"Auto-approved {len(eligible_bonuses)} eligible bonuses with journal entries created")
        if non_eligible_bonuses:
            message_parts.append(f"Moved {len(non_eligible_bonuses)} non-eligible bonuses to confirmed status for manual review")
        
        message = f"Batch confirmation completed. {', '.join(message_parts)}. Batch lines generated for {len(self.batch_line_ids)} farmers. Batch is now confirmed and ready for payment processing."
        
        self.message_post(
            body=message,
            message_type='notification'
        )
        
        # return {
        #     'type': 'ir.actions.client',
        #     'tag': 'display_notification',
        #     'params': {
        #         'title': _('Confirmation Completed'),
        #         'message': f'Successfully processed {len(draft_bonuses)} bonuses from batch {self.name}',
        #         'type': 'success',
        #         'sticky': False,
        #         'next': {'type': 'ir.actions.client', 'tag': 'reload'}
        #     }
        # }

    def _generate_batch_lines(self):
        """Generate batch lines by grouping bonuses by farmer
        
        For non-eligible batches: Create lines for ALL farmers who have bonuses in the time range,
        even if they don't have non-eligible bonuses in this batch. This ensures farmers with
        only eligible bonuses but with deductions get a line (for deduction approval).
        Only link bonuses from the current batch to avoid double-counting.
        
        For eligible/all batches: Only create lines for farmers who have bonuses in this batch.
        """
        self.ensure_one()
        
        # Clear existing batch lines
        self.batch_line_ids.unlink()
        
        # Group bonuses by farmer
        farmer_bonuses = {}
        
        if self.generation_type == 'non_eligible':
            # Step 1: Get all farmers who have ANY bonuses in the time range
            all_period_bonuses = self.env['farmer.bonus'].search([
                ('start_date', '>=', self.bonus_time_range_id.date_start),
                ('end_date', '<=', self.bonus_time_range_id.date_end),
                ('state', '!=', 'cancelled'),
                ('chilling_center_id', 'in', self.chilling_center_ids.ids),
            ])
            
            # Get unique farmers from all period bonuses
            all_farmers_in_period = set(all_period_bonuses.mapped('farmer_id.id'))
            
            # Step 2: For each farmer, only link bonuses from THIS batch (self.bonus_ids)
            for farmer_id in all_farmers_in_period:
                # Get bonuses for this farmer from the current batch only
                farmer_bonuses_in_batch = self.bonus_ids.filtered(lambda b: b.farmer_id.id == farmer_id)
                
                # Create entry even if no bonuses in this batch (deductions will be computed)
                farmer_bonuses[farmer_id] = farmer_bonuses_in_batch.ids
        else:
            # For eligible/all batches, only use bonuses from this batch
            for bonus in self.bonus_ids:
                farmer_id = bonus.farmer_id.id
                if farmer_id not in farmer_bonuses:
                    farmer_bonuses[farmer_id] = []
                farmer_bonuses[farmer_id].append(bonus.id)
        
        # Create batch lines
        batch_line_vals = []
        sequence = 10
        for farmer_id, bonus_ids in farmer_bonuses.items():
            vals = {
                'batch_id': self.id,
                'farmer_id': farmer_id,
                'bonus_ids': [(6, 0, bonus_ids)],
                'sequence': sequence,
            }
            batch_line_vals.append(vals)
            sequence += 10
        
        if batch_line_vals:
            created_lines = self.env['farmer.bonus.batch.line'].create(batch_line_vals)

            # Instead of calling compute methods individually, just flush and invalidate
            # to trigger Odoo's automatic computation in batch mode
            created_lines.flush_recordset()
            created_lines.invalidate_recordset([
                'bonus_count', 'eligible_bonus_count', 'non_eligible_bonus_count', 'bonus_periods',
                'eligible_amount', 'non_eligible_amount', 'total_gross_bonus', 'total_net_bonus', 'total_deductions',
                'unpaid_dues_amount', 'applied_due_ids', 'dues_deduction', 'paying_amount'
            ])

            # Trigger computation by accessing one field - Odoo will compute all depends in batch
            _ = created_lines.mapped('dues_deduction')
            
            # For non-eligible batches, only remove lines that have ZERO non-eligible amount
            # Keep lines with deductions even if they have no actual non-eligible bonuses
            # This allows deductions to be approved and disbursed separately
            if self.generation_type == 'non_eligible':
                lines_to_remove = created_lines.filtered(lambda l: l.non_eligible_amount == 0)
                if lines_to_remove:
                    _logger.info(f"Batch {self.id}: Removing {len(lines_to_remove)} batch lines with zero non-eligible amount")
                    lines_to_remove.unlink()
                    created_lines = created_lines - lines_to_remove

            # Initialize batch approval stage if there are lines requiring approval
            lines_needing_approval = created_lines.filtered(lambda l: l.non_eligible_amount > 0 and not l.non_eligible_approved)
            if lines_needing_approval and not self.batch_approval_stage_id:
                first_stage = self.env['approval.line'].search([
                    ('approval_type', '=', 'farmer_bonus'),
                ], order='sequence asc', limit=1)
                
                if first_stage:
                    self.write({'batch_approval_stage_id': first_stage.id})
            _ = created_lines.mapped('dues_deduction')

            # Process dues payment for each line that has eligible amount
            dues_processed_count = 0
            total_dues_paid = 0.0


            # Filter lines that need dues payment BEFORE looping (more efficient)
            lines_with_dues = created_lines.filtered(
                lambda l: l.applied_due_ids and l.eligible_amount > 0 and l.dues_deduction > 0
            )

            if lines_with_dues:
                _logger.info(f"Batch {self.id}: Processing dues payment for {len(lines_with_dues)} farmers")

                for line in lines_with_dues:
                    _logger.info(f"  Line {line.id} - {line.farmer_id.name}: "
                                f"eligible={line.eligible_amount}, dues={len(line.applied_due_ids)}, "
                                f"deduction={line.dues_deduction}")

                    line._process_dues_payment()
                    dues_processed_count += 1
                    total_dues_paid += line.dues_payment_amount

                # Log dues payment summary
                self.message_post(
                    body=(
                        f"Dues payment processed for {dues_processed_count} farmers "
                        f"from eligible bonuses. Total dues paid: {total_dues_paid:,.2f} "
                        f"{self.currency_id.symbol or ''}."
                    ),
                    message_type='notification'
                )
                _logger.info(f"Batch {self.id}: Completed dues processing. "
                           f"{dues_processed_count} farmers, total: {total_dues_paid}")
            else:
                _logger.info(f"Batch {self.id}: No farmers with dues to process from eligible bonuses")

    def _generate_monthly_periods(self):
        """Generate monthly periods from the bonus time range"""
        self.ensure_one()
        
        if not self.bonus_time_range_id:
            return []
        
        periods = []
        start_date = self.bonus_time_range_id.date_start
        end_date = self.bonus_time_range_id.date_end
        
        current_date = start_date
        
        while current_date <= end_date:
            # Calculate month start and end
            month_start = max(current_date, start_date)
            
            # Get last day of current month
            last_day = calendar.monthrange(current_date.year, current_date.month)[1]
            month_end = datetime(current_date.year, current_date.month, last_day).date()
            month_end = min(month_end, end_date)
            
            # Generate period name
            period_name = f"{current_date.strftime('%B %Y')}"
            
            periods.append((month_start, month_end, period_name))
            
            # Move to next month
            if current_date.month == 12:
                current_date = datetime(current_date.year + 1, 1, 1).date()
            else:
                current_date = datetime(current_date.year, current_date.month + 1, 1).date()
        
        return periods

    def _get_active_farmers(self):
        """Get active farmers from selected chilling centers"""
        self.ensure_one()
        
        domain = [('|'),
            ('is_farmer', '=', True),('is_society_manager', '=', True),
            ('active_status', '=', 'active'),
            ('company_id', 'in', self.chilling_center_ids.ids)
        ]
        2,816.00
        farmers = self.env['res.partner'].search(domain)
        return farmers

    def _get_farmers_with_collections_optimized(self, monthly_periods):
        """Get all farmers with collections in the entire batch period in one query (optimized)"""
        self.ensure_one()

        if not monthly_periods:
            return set()

        # Get the overall date range
        overall_start = min(period[0] for period in monthly_periods)
        overall_end = max(period[1] for period in monthly_periods)

        # Single query to get all collections in the batch period for active farmers
        farmer_ids = self._get_active_farmers().ids

        collections = self.env['milk.collection.line'].search([
            ('partner_id', 'in', farmer_ids),
            ('state', '=', 'complete'),
            ('collection_date', '>=', overall_start),
            ('collection_date', '<=', overall_end)
        ])

        # Build a set of farmer-period combinations that have collections
        farmers_with_collections = set()

        for collection in collections:
            farmer_id = collection.partner_id.id
            collection_date = collection.collection_date

            # Check which period this collection belongs to
            for period_start, period_end, period_name in monthly_periods:
                if period_start <= collection_date <= period_end:
                    period_key = f"{farmer_id}_{period_start}_{period_end}"
                    farmers_with_collections.add(period_key)
                    break  # Move to next collection once period is found

        return farmers_with_collections


    def action_cancel(self):
        """Cancel the batch and all related bonuses"""
        for record in self:
            if record.state == 'completed':
                raise UserError(_("Completed batches cannot be cancelled."))

            # Cancel all related bonuses that are not already cancelled or paid
            bonuses_to_cancel = record.bonus_ids.filtered(lambda b: b.state not in ('cancelled', 'paid'))
            if bonuses_to_cancel:
                for bonus in bonuses_to_cancel:
                    bonus.action_cancel()
                record.message_post(
                    body=f"Batch cancelled. {len(bonuses_to_cancel)} bonuses were also cancelled.",
                    message_type='notification'
                )

            record.write({'state': 'cancelled'})

    def action_reset_to_draft(self):
        """Reset batch to draft state and reset all related bonuses"""
        for record in self:
            # Reset all related bonuses that are not paid
            bonuses_to_reset = record.bonus_ids.filtered(lambda b: b.state != 'paid')
            if bonuses_to_reset:
                for bonus in bonuses_to_reset:
                    if bonus.state == 'cancelled':
                        # For cancelled bonuses, just reset to draft
                        bonus.write({'state': 'draft'})
                        bonus._compute_farmer_bonus_stage()
                        bonus._log_approval_history(action_type='draft', note="Farmer bonus reset to draft from cancelled state.")
                        bonus.message_post(body="Farmer bonus reset to draft from cancelled state.")
                    else:
                        # For other states, use the normal action_draft which handles dues reversal
                        bonus.action_draft()

                record.message_post(
                    body=f"Batch reset to draft. {len(bonuses_to_reset)} bonuses were also reset to draft.",
                    message_type='notification'
                )

            record.write({
                'state': 'draft',
                'processed_date': False,
                'processed_by': False,
                'processing_notes': False
            })

    def action_view_all_bonuses(self):
        """View all bonuses from this batch"""
        self.ensure_one()
        
        return {
            'name': f'All Bonuses - {self.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.bonus',
            'view_mode': 'list,form',
            'domain': [('batch_id', '=', self.id)],
            'context': {
                'default_batch_id': self.id,
                'search_default_group_farmer': 1,
            },
            'target': 'current',
        }

    # def action_view_confirmed_bonuses(self):
    #     """View confirmed bonuses from this batch"""
    #     self.ensure_one()
    #
    #     return {
    #         'name': f'Confirmed Bonuses - {self.name}',
    #         'type': 'ir.actions.act_window',
    #         'res_model': 'farmer.bonus',
    #         'view_mode': 'list,form',
    #         'domain': [
    #             ('batch_id', '=', self.id),
    #             ('state', '=', 'confirmed')
    #         ],
    #         'context': {
    #             'default_batch_id': self.id,
    #             'search_default_group_farmer': 1,
    #         },
    #         'target': 'current',
    #     }


    def action_view_journal_entries(self):
        """View journal entries created from batch lines"""
        self.ensure_one()
        
        # Get all journal entries from batch lines
        journal_entries = self.batch_line_ids.mapped('move_id').filtered(lambda m: m and m.id)

        if not journal_entries:
            raise UserError(_("No journal entries found for this batch. Please ensure batch lines are confirmed and journal entries have been created."))

        return {
            'name': _(f'Journal Entries - {self.name}'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('id', 'in', journal_entries.ids)],
            'context': {
                'search_default_group_by_journal': 1,
            },
            'target': 'current',
        }

    def action_view_batch_lines(self):
        """View batch lines from this batch"""
        self.ensure_one()
        
        # Use explicit views list to avoid mismatches between a single view_id and multiple view modes.
        list_view = self.env.ref('farmer_bonus.view_farmer_bonus_batch_line_list')
        return {
            'name': _(f'Batch Lines - {self.name}'),
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.bonus.batch.line',
            'view_mode': 'list,form',
            'views': [(list_view.id, 'list'), (False, 'form')],
            'domain': [('batch_id', '=', self.id)],
            'context': {
                'default_batch_id': self.id,
                'search_default_group_by_chilling_center': 1,
            },
            'target': 'current',
        }

    def action_post_approved_bonuses(self):
        """Post all approved bonuses in this batch - create and post journal entries from batch lines"""
        self.ensure_one()
        
        # Check if batch lines exist
        if not self.batch_line_ids:
            raise UserError(_("No batch lines found. Please confirm the batch first to generate batch lines."))

        # Filter batch lines with paying amount > 0
        lines_to_post = self.batch_line_ids.filtered(lambda l: l.paying_amount > 0)

        if not lines_to_post:
            raise UserError(_("No batch lines with paying amount found to create journal entries for."))

        # Create and post journal entries for each batch line
        successfully_posted = 0
        failed_posts = []
        
        for line in lines_to_post:
            try:
                # Create journal entry if not exists
                if not line.move_id:
                    line.action_create_journal_entry()

                # Post the journal entry
                if line.move_id and line.move_id.state == 'draft':
                    line.action_post_journal_entry()

                successfully_posted += 1
            except Exception as e:
                failed_posts.append(f"{line.farmer_id.name}: {str(e)}")

        # Move batch to posted state
        self.write({'state': 'posted'})
        
        # Post message in chatter
        message = f"Batch journal posting completed. Successfully created and posted {successfully_posted} journal entries from batch lines."
        if failed_posts:
            message += f"\n\nFailed posts ({len(failed_posts)}):\n" + "\n".join(failed_posts)
        
        self.message_post(
            body=message,
            message_type='notification'
        )
        
        # return {
        #     'type': 'ir.actions.client',
        #     'tag': 'display_notification',
        #     'params': {
        #         'title': _('Journal Posting Completed'),
        #         'message': f'Successfully created and posted {successfully_posted} journal entries from batch {self.name}',
        #         'type': 'success' if not failed_posts else 'warning',
        #         'sticky': bool(failed_posts),
        #         'next': {'type': 'ir.actions.client', 'tag': 'reload'}
        #     }
        # }


    # def action_approve_all_confirmed_bonuses(self):
    #     """Approve all confirmed bonuses in this batch (for non-eligible bonuses requiring manual approval)"""
    #     self.ensure_one()
    #
    #     # Get all bonuses in confirmed state (non-eligible bonuses waiting for manual approval)
    #     confirmed_bonuses = self.bonus_ids.filtered(lambda b: b.state == 'confirmed')
    #
    #     if not confirmed_bonuses:
    #         raise UserError(_("No confirmed bonuses found in this batch to approve."))
    #
    #     # Process confirmed bonuses using action_approve (creates journal entries)
    #     successfully_approved = 0
    #     failed_approvals = []
    #
    #     for bonus in confirmed_bonuses:
    #         try:
    #             bonus.action_approve()  # This will move to approved and create journal entry
    #             successfully_approved += 1
    #         except Exception as e:
    #             failed_approvals.append(f"{bonus.name}: {str(e)}")
    #
    #     # Post message in chatter
    #     message = f"Manual approval completed. Successfully approved {successfully_approved} confirmed bonuses with journal entries created."
    #     if failed_approvals:
    #         message += f"\n\nFailed approvals ({len(failed_approvals)}):\n" + "\n".join(failed_approvals)
    #
    #     self.message_post(
    #         body=message,
    #         message_type='notification'
    #     )
    #
    #     return {
    #         'type': 'ir.actions.client',
    #         'tag': 'display_notification',
    #         'params': {
    #             'title': _('Manual Approval Completed'),
    #             'message': f'Successfully approved {successfully_approved} confirmed bonuses from batch {self.name}',
    #             'type': 'success' if not failed_approvals else 'warning',
    #             'sticky': bool(failed_approvals),
    #             'next': {'type': 'ir.actions.client', 'tag': 'reload'}
    #         }
    #     }

    @api.depends('name', 'bonus_time_range_id', 'state')
    def _compute_display_name(self):
        """Custom name display"""
        for record in self:
            if record.bonus_time_range_id:
                record.display_name = f"{record.name} ({record.bonus_time_range_id.display_name})"
            else:
                record.display_name = record.name or 'New Batch'
    
    def action_batch_approve_non_eligible(self):
        """Batch-level approval: Approve non-eligible amounts for all eligible batch lines at current stage"""
        self.ensure_one()
        
        if not self.batch_approval_stage_id:
            # Initialize batch approval stage to first stage
            first_stage = self.env['approval.line'].search([
                ('approval_type', '=', 'farmer_bonus'),
            ], order='sequence asc', limit=1)
            
            if not first_stage:
                raise UserError(_("No approval stages configured for farmer bonus. Please configure approval stages first."))
            
            self.batch_approval_stage_id = first_stage.id
        
        current_stage = self.batch_approval_stage_id
        
        # Check if current user is in the approvers list for this stage
        if self.env.user not in current_stage.user_ids:
            raise UserError(_("You are not allowed to approve at stage '%s'. Only the following users can approve: %s") % (
                current_stage.name,
                ', '.join(current_stage.user_ids.mapped('name'))
            ))
        
        # Get batch lines eligible for approval at this stage
        # Lines must:
        # 1. Have non_eligible_amount > 0
        # 2. Have approval_stage_id set (not rejected)
        # 3. Be at current batch approval stage OR below (to catch up lines at lower stages)
        lines_to_approve = self.batch_line_ids.filtered(
            lambda l: l.non_eligible_amount > 0 and 
                     l.approval_stage_id and
                     l.approval_stage_id.sequence <= current_stage.sequence and
                     not l.non_eligible_approved
        )
        
        if not lines_to_approve:
            raise UserError(_("No batch lines found requiring approval at stage '%s'.") % current_stage.name)
        
        # Find next approval stage
        next_stage = self.env['approval.line'].search([
            ('approval_type', '=', 'farmer_bonus'),
            ('sequence', '>', current_stage.sequence)
        ], order='sequence', limit=1)
        
        successfully_approved = 0
        failed_approvals = []
        
        if next_stage:
            # Move lines to next stage
            for line in lines_to_approve:
                try:
                    line.write({
                        'approval_stage_id': next_stage.id,
                    })
                    
                    # Post message on line
                    line.message_post(
                        body=_("Batch approval: Stage moved from '%s' to '%s' by %s") % (
                            current_stage.name,
                            next_stage.name,
                            self.env.user.name
                        ),
                        message_type='notification'
                    )
                    
                    successfully_approved += 1
                except Exception as e:
                    failed_approvals.append(f"{line.farmer_id.name}: {str(e)}")
            
            # Move batch to next stage
            self.write({
                'batch_approval_stage_id': next_stage.id,
            })
            
            message = _(
                "Batch approval stage moved from '%s' to '%s'. "
                "%d batch lines advanced to next stage."
            ) % (current_stage.name, next_stage.name, successfully_approved)
            
        else:
            # Final approval - approve all lines
            for line in lines_to_approve:
                try:
                    # Call individual line approval which handles dues payment
                    line.action_approve_non_eligible()
                    successfully_approved += 1
                except Exception as e:
                    failed_approvals.append(f"{line.farmer_id.name}: {str(e)}")
            
            message = _(
                "Final batch approval completed at stage '%s'. "
                "%d batch lines approved with non-eligible amounts."
            ) % (current_stage.name, successfully_approved)
        
        # Post message on batch
        if failed_approvals:
            message += _("\n\nFailed approvals (%d):\n%s") % (
                len(failed_approvals),
                "\n".join(failed_approvals)
            )
        
        self.message_post(
            body=message,
            message_type='notification'
        )
        
        # Return success without sticky notification to allow page refresh
        return True
    
    def action_batch_reject_non_eligible(self):
        """Batch-level rejection: Reject non-eligible amounts for all batch lines at current stage"""
        self.ensure_one()
        
        if not self.batch_approval_stage_id:
            raise UserError(_("No approval stage set for this batch."))
        
        current_stage = self.batch_approval_stage_id
        
        # Check if current user is in the approvers list for this stage
        if self.env.user not in current_stage.user_ids:
            raise UserError(_("You are not allowed to reject at stage '%s'. Only the following users can reject: %s") % (
                current_stage.name,
                ', '.join(current_stage.user_ids.mapped('name'))
            ))
        
        # Get batch lines at current stage
        lines_to_reject = self.batch_line_ids.filtered(
            lambda l: l.approval_stage_id and 
                     l.approval_stage_id.id == current_stage.id and
                     l.non_eligible_amount > 0 and
                     not l.non_eligible_approved
        )
        
        if not lines_to_reject:
            raise UserError(_("No batch lines found at stage '%s' to reject.") % current_stage.name)
        
        successfully_rejected = 0
        
        for line in lines_to_reject:
            line.write({
                'approval_stage_id': False,
            })
            
            # Post message on line
            line.message_post(
                body=_("Batch rejection: Non-eligible amount rejected at stage '%s' by %s") % (
                    current_stage.name,
                    self.env.user.name
                ),
                message_type='notification'
            )
            
            successfully_rejected += 1
        
        # Reset batch approval stage
        self.write({
            'batch_approval_stage_id': False,
        })
        
        message = _(
            "Batch rejection completed at stage '%s'. "
            "%d batch lines rejected."
        ) % (current_stage.name, successfully_rejected)
        
        self.message_post(
            body=message,
            message_type='notification'
        )
        
        # Return success without sticky notification to allow page refresh
        return True
    
    def action_send_back_batch_approval(self):
        """Send back batch approval to previous stage"""
        self.ensure_one()
        
        if not self.batch_approval_stage_id:
            raise UserError(_("No approval stage set for this batch."))
        
        current_stage = self.batch_approval_stage_id
        
        # Check if current user is in the approvers list for this stage
        if self.env.user not in current_stage.user_ids:
            raise UserError(_("You are not allowed to send back at stage '%s'. Only the following users can send back: %s") % (
                current_stage.name,
                ', '.join(current_stage.user_ids.mapped('name'))
            ))
        
        # Find previous approval stage
        previous_stage = self.env['approval.line'].search([
            ('approval_type', '=', 'farmer_bonus'),
            ('sequence', '<', current_stage.sequence)
        ], order='sequence desc', limit=1)
        
        if not previous_stage:
            raise UserError(_("Cannot send back from the first approval stage '%s'.") % current_stage.name)
        
        # Get batch lines at current stage that need to be sent back
        lines_to_send_back = self.batch_line_ids.filtered(
            lambda l: l.approval_stage_id and 
                     l.approval_stage_id.id == current_stage.id and
                     l.non_eligible_amount > 0 and
                     not l.non_eligible_approved
        )
        
        if not lines_to_send_back:
            raise UserError(_("No batch lines found at stage '%s' to send back.") % current_stage.name)
        
        successfully_sent_back = 0
        
        for line in lines_to_send_back:
            line.write({
                'approval_stage_id': previous_stage.id,
            })
            
            # Post message on line
            line.message_post(
                body=_("Batch send back: Stage moved from '%s' to '%s' by %s") % (
                    current_stage.name,
                    previous_stage.name,
                    self.env.user.name
                ),
                message_type='notification'
            )
            
            successfully_sent_back += 1
        
        # Move batch to previous stage
        self.write({
            'batch_approval_stage_id': previous_stage.id,
        })
        
        message = _(
            "Batch approval sent back from '%s' to '%s'. "
            "%d batch lines moved to previous stage."
        ) % (current_stage.name, previous_stage.name, successfully_sent_back)
        
        self.message_post(
            body=message,
            message_type='notification'
        )
        
        # Return success without sticky notification to allow page refresh
        return True


class FarmerBonusBatchSummary(models.Model):
    """Company-wise summary for farmer bonus batch"""
    _name = 'farmer.bonus.batch.summary'
    _description = 'Farmer Bonus Batch Summary'
    _rec_name = 'company_id'
    _order = 'company_id'

    # Basic Information
    batch_id = fields.Many2one('farmer.bonus.batch', string='Batch', required=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', string='Chilling Center', required=True)
    
    # Farmer Count
    total_farmers = fields.Integer(string='Total Farmers', help='Number of unique farmers with bonuses in this chilling center')
    
    # Bonus Count Statistics
    total_bonuses = fields.Integer(string='Total Bonuses')
    eligible_bonuses = fields.Integer(string='Total Eligible')
    non_eligible_bonuses = fields.Integer(string='Total Non-Eligible')

    # Amount Statistics - Net Bonus (with deductions)
    total_bonus_amount = fields.Monetary(string='Total Net Bonus Amount', currency_field='currency_id')
    eligible_bonus_amount = fields.Monetary(string='Eligible Net Bonus Amount', currency_field='currency_id')
    non_eligible_bonus_amount = fields.Monetary(string='Non-Eligible Net Bonus Amount', currency_field='currency_id')
    
    # Amount Statistics - Gross Bonus (without deductions)
    total_gross_amount = fields.Monetary(string='Total Gross Bonus Amount', currency_field='currency_id')
    eligible_gross_amount = fields.Monetary(string='Eligible Gross Bonus Amount', currency_field='currency_id')
    non_eligible_gross_amount = fields.Monetary(string='Non-Eligible Gross Bonus Amount', currency_field='currency_id')
    
    # Amount Statistics - Amount to Pay (actual payment)
    total_amount_to_pay = fields.Monetary(string='Total Amount to Pay', currency_field='currency_id')
    eligible_amount_to_pay = fields.Monetary(string='Eligible Amount to Pay', currency_field='currency_id')
    non_eligible_amount_to_pay = fields.Monetary(string='Non-Eligible Amount to Pay', currency_field='currency_id')
    
    # Percentages
    eligible_percentage = fields.Float(string='Eligible %', compute='_compute_percentages', store=True)
    non_eligible_percentage = fields.Float(string='Non-Eligible %', compute='_compute_percentages', store=True)

    # Currency
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    
    @api.depends('eligible_bonuses', 'non_eligible_bonuses', 'total_bonuses')
    def _compute_percentages(self):
        """Compute eligibility percentages"""
        for record in self:
            if record.total_bonuses > 0:
                record.eligible_percentage = (record.eligible_bonuses / record.total_bonuses) * 100
                record.non_eligible_percentage = (record.non_eligible_bonuses / record.total_bonuses) * 100
            else:
                record.eligible_percentage = 0
                record.non_eligible_percentage = 0



class MilkCollection(models.Model):
    _inherit = 'milk.collection'

    @api.constrains('date')
    def _check_bonus_date(self):
        for record in self:
            if record.date:
                existing_bonus = self.env['farmer.bonus.batch'].sudo().search([
                    ('bonus_time_range_id.date_start', '<=', record.date),
                    ('bonus_time_range_id.date_end', '>=', record.date),
                    ('chilling_center_ids', 'in', record.chilling_center_id.id),
                    ('state', 'not in', ('draft', 'cancelled'))
                ], limit=1)

                if existing_bonus:
                    raise UserError(_(
                        "Milk collection on %s is not allowed because it falls within a farmer bonus (%s)!") %
                                    (record.date.strftime('%d-%m-%Y'), existing_bonus.name))
