# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import calendar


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

    @api.depends('name', 'bonus_time_range_id', 'state')
    def _compute_display_name(self):
        """Compute display name"""
        for record in self:
            if record.bonus_time_range_id:
                record.display_name = f"{record.name} ({record.bonus_time_range_id.display_name})"
            else:
                record.display_name = record.name or 'New Batch'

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
                        farmer_bonuses_created += 1
                        total_bonuses_created += 1
                        farmer_has_any_collection = True

                # Track farmers with and without collections
                if farmer_has_any_collection:
                    farmers_with_collections_count += 1
                    if farmer_bonuses_created > 0:
                        processing_notes.append(f"Generated {farmer_bonuses_created} bonuses for {farmer.name}")
                    if farmer_bonuses_skipped > 0:
                        processing_notes.append(f"  ({farmer_bonuses_skipped} bonuses skipped as they already exist)")
                else:
                    farmers_skipped += 1
                    if farmer_bonuses_skipped == 0:
                        processing_notes.append(f"Skipped {farmer.name} (no collections in any period)")
                    else:
                        processing_notes.append(f"Skipped {farmer.name} ({farmer_bonuses_skipped} bonuses already exist, no new collections)")

            # Update processing notes and move to confirmed state
            final_notes = f"Batch processed successfully.\n"
            final_notes += f"Total bonuses created: {total_bonuses_created}\n"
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
            self.message_post(
                body=f"Batch processing completed. Generated {total_bonuses_created} bonuses for {farmers_with_collections_count} farmers (out of {len(farmers)} total farmers) across {len(monthly_periods)} monthly periods. {farmers_skipped} farmers were skipped due to no collections. All bonuses created in draft state.",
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
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Confirmation Completed'),
                'message': f'Successfully processed {len(draft_bonuses)} bonuses from batch {self.name}',
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.client', 'tag': 'reload'}
            }
        }

    def _generate_batch_lines(self):
        """Generate batch lines by grouping bonuses by farmer"""
        self.ensure_one()
        
        # Clear existing batch lines
        self.batch_line_ids.unlink()
        
        # Group bonuses by farmer
        farmer_bonuses = {}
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
            self.env['farmer.bonus.batch.line'].create(batch_line_vals)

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
        
        domain = [
            ('is_farmer', '=', True),
            ('active_status', '=', 'active'),
            ('company_id', 'in', self.chilling_center_ids.ids)
        ]
        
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

    def action_view_eligible_bonuses(self):
        """View eligible bonuses from this batch"""
        self.ensure_one()
        
        return {
            'name': f'Eligible Bonuses - {self.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.bonus',
            'view_mode': 'list,form',
            'domain': [
                ('batch_id', '=', self.id),
                ('is_eligible', '=', True)
            ],
            'context': {
                'default_batch_id': self.id,
                'search_default_group_farmer': 1,
            },
            'target': 'current',
        }

    def action_view_non_eligible_bonuses(self):
        """View non-eligible bonuses from this batch"""
        self.ensure_one()
        
        return {
            'name': f'Non-Eligible Bonuses - {self.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.bonus',
            'view_mode': 'list,form',
            'domain': [
                ('batch_id', '=', self.id),
                ('is_eligible', '=', False)
            ],
            'context': {
                'default_batch_id': self.id,
                'search_default_group_farmer': 1,
            },
            'target': 'current',
        }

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

    def action_view_approved_bonuses(self):
        """View approved bonuses from this batch"""
        self.ensure_one()
        
        return {
            'name': f'Approved Bonuses - {self.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.bonus',
            'view_mode': 'list,form',
            'domain': [
                ('batch_id', '=', self.id),
                ('state', '=', 'approved')
            ],
            'context': {
                'default_batch_id': self.id,
                'search_default_group_farmer': 1,
            },
            'target': 'current',
        }

    def action_view_posted_bonuses(self):
        """View posted bonuses from this batch"""
        self.ensure_one()
        
        return {
            'name': f'Posted Bonuses - {self.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.bonus',
            'view_mode': 'list,form',
            'domain': [
                ('batch_id', '=', self.id),
                ('state', '=', 'posted')
            ],
            'context': {
                'default_batch_id': self.id,
                'search_default_group_farmer': 1,
            },
            'target': 'current',
        }

    def action_view_paid_bonuses(self):
        """View paid bonuses from this batch"""
        self.ensure_one()
        
        return {
            'name': f'Paid Bonuses - {self.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.bonus',
            'view_mode': 'list,form',
            'domain': [
                ('batch_id', '=', self.id),
                ('state', '=', 'paid')
            ],
            'context': {
                'default_batch_id': self.id,
                'search_default_group_farmer': 1,
            },
            'target': 'current',
        }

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
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Journal Posting Completed'),
                'message': f'Successfully created and posted {successfully_posted} journal entries from batch {self.name}',
                'type': 'success' if not failed_posts else 'warning',
                'sticky': bool(failed_posts),
                'next': {'type': 'ir.actions.client', 'tag': 'reload'}
            }
        }
    
    def action_pay_posted_bonuses(self):
        """Pay all posted bonuses in this batch"""
        self.ensure_one()
        
        posted_bonuses = self.bonus_ids.filtered(lambda b: b.state == 'posted')
        if not posted_bonuses:
            raise UserError(_("No posted bonuses found in this batch to pay."))
        
        # Mark all posted bonuses as paid
        for bonus in posted_bonuses:
            bonus.action_pay()
        
        # Move batch to completed state
        self.write({'state': 'completed'})
        
        # Post message in chatter
        self.message_post(
            body=f"Batch payment completed. Paid {len(posted_bonuses)} posted bonuses. Total amount: {sum(posted_bonuses.mapped('net_bonus'))}. Batch is now completed.",
            message_type='notification'
        )
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Payment Completed'),
                'message': f'Successfully paid {len(posted_bonuses)} bonuses from batch {self.name}',
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.client', 'tag': 'reload'}
            }
        }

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


class FarmerBonusBatchSummary(models.Model):
    """Company-wise summary for farmer bonus batch"""
    _name = 'farmer.bonus.batch.summary'
    _description = 'Farmer Bonus Batch Summary'
    _rec_name = 'company_id'
    _order = 'company_id'

    # Basic Information
    batch_id = fields.Many2one('farmer.bonus.batch', string='Batch', required=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', string='Chilling Center', required=True)
    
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
