# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from datetime import datetime


class BonusPayment(models.Model):
    _name = 'bonus.payment'
    _description = 'Bonus Payment for Farmer Bonus Batches'
    _order = 'payment_date desc, id desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    # Basic Information
    name = fields.Char(
        string='Payment Reference',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New')
    )
    
    payment_date = fields.Date(
        string='Payment Date',
        required=True,
        default=fields.Date.context_today,
        tracking=True,
        readonly=True,
    )
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('paid', 'Paid'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', tracking=True, required=True)
    
    # Bonus Batch Integration
    bonus_batch_id = fields.Many2one(
        'farmer.bonus.batch',
        string='Bonus Batch',
        domain=[('state', '=', 'posted')],
        tracking=True,
        readonly=True,
        help="Select a posted bonus batch to process payments"
    )
    
    batch_state = fields.Selection(
        related='bonus_batch_id.state',
        string='Batch Status',
        store=True
    )

    payment_type = fields.Selection([
        ('bill', 'Bill Payment'),
        ('bonus', 'Bonus Payment')
    ], string='Payment Type')
    
    # Company and Currency
    company_id = fields.Many2one(
        'res.company',
        string='Payment Cost Center',
        required=True,
        default=lambda self: self.env.company,
        readonly=True,
    )
    
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        required=True,
        default=lambda self: self.env.company.currency_id,
        readonly=True,
    )
    
    # Payment Journal
    journal_id = fields.Many2one(
        'account.journal',
        string='Payment Journal',
        domain=[('type', 'in', ['bank', 'cash'])],
        required=True,
        readonly=True,
        help="Bank or cash journal for payment processing"
    )
    
    # Payment Lines
    payment_line_ids = fields.One2many(
        'bonus.payment.line',
        'payment_id',
        string='Payment Lines',
        readonly=True,
    )
    
    # Computed Fields
    total_amount = fields.Monetary(
        string='Total Payment Amount',
        currency_field='currency_id',
        compute='_compute_payment_totals',
        store=True
    )
    
    farmer_count = fields.Integer(
        string='Number of Farmers',
        compute='_compute_payment_totals',
        store=True
    )
    
    bonus_count = fields.Integer(
        string='Number of Bonuses',
        compute='_compute_payment_totals',
        store=True
    )
    
    # Company Summary
    company_summary_ids = fields.One2many(
        'bonus.payment.company.summary',
        'payment_id',
        string='Company Summary',
        compute='_compute_company_summary',
        store=True,
        help="Company-wise payment summary"
    )
    
    # Journal Entry
    move_id = fields.Many2one(
        'account.move',
        string='Payment Journal Entry',
        readonly=True,
        copy=False,
        help="Journal entry created for this payment"
    )
    
    # Payment Information
    description = fields.Text(
        string='Payment Description',
        readonly=True,
    )
    
    payment_method = fields.Char(
        string='Payment Method',
        readonly=True,
        help="Method used for payment (e.g., Bank Transfer, Cash, Mobile Banking)"
    )
    
    # Reconciliation Status
    reconciled = fields.Boolean(
        string='Reconciled',
        default=False,
        readonly=True,
        help="Indicates if payment has been reconciled with bonus journal entries"
    )
    
    reconciled_entries_count = fields.Integer(
        string='Reconciled Entries',
        compute='_compute_reconciliation_info',
        store=True
    )
    
    @api.model
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('bonus.payment') or _('New')
        return super(BonusPayment, self).create(vals)
    
    @api.depends('payment_line_ids.amount', 'payment_line_ids.bonus_ids')
    def _compute_payment_totals(self):
        for record in self:
            record.total_amount = sum(line.amount for line in record.payment_line_ids)
            record.farmer_count = len(record.payment_line_ids.mapped('partner_id'))
            record.bonus_count = len(record.payment_line_ids.mapped('bonus_ids'))
    
    @api.depends('payment_line_ids.company_id', 'payment_line_ids.amount', 'payment_line_ids.bonus_ids')
    def _compute_company_summary(self):
        """Compute company-wise payment summary"""
        for record in self:
            # Clear existing summary records
            record.company_summary_ids.unlink()
            
            if not record.payment_line_ids:
                continue
                
            # Group payment lines by company
            company_groups = {}
            for line in record.payment_line_ids:
                company = line.company_id
                if not company:
                    continue
                    
                if company.id not in company_groups:
                    company_groups[company.id] = {
                        'company': company,
                        'lines': [],
                        'total_amount': 0,
                        'farmer_count': 0,
                        'bonus_count': 0,
                        'total_gross_bonus': 0,
                        'total_deductions': 0,
                        'total_net_bonus': 0,
                        'bonus_periods': set(),
                    }
                
                company_groups[company.id]['lines'].append(line)
                company_groups[company.id]['total_amount'] += line.amount
                company_groups[company.id]['bonus_count'] += line.bonus_count
                company_groups[company.id]['total_gross_bonus'] += line.total_gross_bonus
                company_groups[company.id]['total_deductions'] += line.total_deductions
                company_groups[company.id]['total_net_bonus'] += line.total_net_bonus
                
                # Add unique bonus periods
                if line.bonus_periods:
                    for period in line.bonus_periods.split(', '):
                        company_groups[company.id]['bonus_periods'].add(period.strip())
            
            # Create summary records
            summary_lines = []
            for company_data in company_groups.values():
                company = company_data['company']
                farmer_count = len(set(line.partner_id.id for line in company_data['lines']))
                
                # Format periods
                periods = sorted(company_data['bonus_periods'])
                if len(periods) <= 3:
                    periods_str = ', '.join(periods)
                else:
                    periods_str = ', '.join(periods[:3]) + f' (+{len(periods) - 3} more)'
                
                summary_lines.append((0, 0, {
                    'company_id': company.id,
                    'farmer_count': farmer_count,
                    'bonus_count': company_data['bonus_count'],
                    'total_amount': company_data['total_amount'],
                    'total_gross_bonus': company_data['total_gross_bonus'],
                    'total_deductions': company_data['total_deductions'],
                    'total_net_bonus': company_data['total_net_bonus'],
                    'bonus_periods': periods_str,
                }))
            
            record.company_summary_ids = summary_lines
    
    @api.depends('move_id', 'payment_line_ids.bonus_ids.move_id')
    def _compute_reconciliation_info(self):
        for record in self:
            if not record.move_id:
                record.reconciled_entries_count = 0
                continue
                
            # Count reconciled journal entries
            bonus_moves = record.payment_line_ids.mapped('bonus_ids.move_id')
            reconciled_count = 0
            
            for bonus_move in bonus_moves:
                if bonus_move.line_ids.filtered('reconciled'):
                    reconciled_count += 1
                    
            record.reconciled_entries_count = reconciled_count
    
    @api.onchange('bonus_batch_id')
    def _onchange_bonus_batch_id(self):
        """Load payment lines when batch is selected"""
        if self.bonus_batch_id:
            self._load_batch_payment_lines()
    
    def _load_batch_payment_lines(self):
        """Load payment lines from selected bonus batch"""
        if not self.bonus_batch_id:
            return
        
        # Clear existing lines
        self.payment_line_ids = [(5, 0, 0)]
        
        # Get posted bonuses from the batch
        posted_bonuses = self.bonus_batch_id.bonus_ids.filtered(
            lambda b: b.state == 'posted' and b.amount_to_pay > 0 and b.move_id
        )
        
        if not posted_bonuses:
            raise UserError(_(
                'No posted bonuses with journal entries found in batch "%s".\n'
                'Please ensure the batch has been posted and contains bonuses ready for payment.'
            ) % self.bonus_batch_id.name)
        
        # Group bonuses by farmer
        farmer_groups = {}
        for bonus in posted_bonuses:
            farmer = bonus.farmer_id
            if farmer.id not in farmer_groups:
                farmer_groups[farmer.id] = {
                    'farmer': farmer,
                    'bonuses': self.env['farmer.bonus'],
                    'total_amount': 0,
                }
            farmer_groups[farmer.id]['bonuses'] |= bonus
            farmer_groups[farmer.id]['total_amount'] += bonus.amount_to_pay
        
        # Create payment lines
        lines = []
        sequence = 1
        for farmer_data in farmer_groups.values():
            farmer = farmer_data['farmer']
            bonuses = farmer_data['bonuses']
            
            # Create period description
            periods = set()
            for bonus in bonuses:
                start_date = bonus.start_date.strftime('%b %Y') if bonus.start_date else 'Unknown'
                periods.add(start_date)
            
            period_str = ', '.join(sorted(periods))
            if len(periods) > 3:
                period_list = sorted(periods)
                period_str = ', '.join(period_list[:3]) + f' (+{len(periods)-3} more)'
            
            lines.append((0, 0, {
                'sequence': sequence,
                'partner_id': farmer.id,
                'company_id': farmer.company_id.id if farmer.company_id else False,
                'amount': farmer_data['total_amount'],
                'description': f'Bonus payment for {period_str} - {len(bonuses)} bonuses',
                'bonus_ids': [(6, 0, bonuses.ids)],
            }))
            sequence += 1
        
        self.payment_line_ids = lines
        
        # Set description
        self.description = f'Payment for bonus batch {self.bonus_batch_id.name} - {len(farmer_groups)} farmers'
    
    def action_load_batch_lines(self):
        """Manual action to reload batch payment lines"""
        self.ensure_one()
        if self.state != 'draft':
            raise UserError(_('Payment lines can only be loaded in draft state.'))
        
        self._load_batch_payment_lines()
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Payment Lines Loaded'),
                'message': _('Loaded %d payment lines for %d farmers from batch %s') % (
                    len(self.payment_line_ids), self.farmer_count, self.bonus_batch_id.name
                ),
                'type': 'success',
                'sticky': False,
            }
        }
    
    def action_confirm(self):
        """Confirm the payment"""
        self.ensure_one()
        
        if not self.payment_line_ids:
            raise UserError(_('Please load payment lines before confirming.'))
        
        if self.total_amount <= 0:
            raise UserError(_('Total payment amount must be greater than zero.'))
        
        # Validate that all bonuses are still in posted state
        all_bonuses = self.payment_line_ids.mapped('bonus_ids')
        non_posted_bonuses = all_bonuses.filtered(lambda b: b.state != 'posted')
        
        if non_posted_bonuses:
            raise UserError(_(
                'Some bonuses are no longer in posted state:\n%s\n'
                'Please reload the payment lines.'
            ) % '\n'.join(non_posted_bonuses.mapped('name')))
        
        self.state = 'confirmed'
        self.message_post(body=_('Payment confirmed for batch %s.') % self.bonus_batch_id.name)
    
    def action_pay(self):
        """Process the payment and reconcile with bonus journal entries"""
        self.ensure_one()
        
        if self.state != 'confirmed':
            raise UserError(_('Only confirmed payments can be processed.'))
        
        # Create payment journal entry
        self._create_payment_journal_entry()
        
        # Reconcile with bonus journal entries
        self._reconcile_bonus_entries()
        
        # Update bonus records to paid state
        self._update_bonus_records()
        
        # Update batch state if all bonuses are paid
        self._check_batch_completion()
        
        self.state = 'paid'
        self.reconciled = True
        
        self.message_post(
            body=_('Payment processed successfully. %d bonuses updated to paid status.') % self.bonus_count
        )
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Payment Processed'),
                'message': _('Payment %s processed successfully for %d farmers') % (
                    self.name, self.farmer_count
                ),
                'type': 'success',
                'sticky': False,
            }
        }
    
    def _create_payment_journal_entry(self):
        """Create the payment journal entry"""
        if self.move_id:
            return self.move_id
        
        move_vals = {
            'journal_id': self.journal_id.id,
            'date': self.payment_date,
            'ref': f'Bonus Payment {self.name} - Batch {self.bonus_batch_id.name}',
            'move_type': 'entry',
            'line_ids': self._prepare_payment_move_lines(),
        }
        
        move = self.env['account.move'].create(move_vals)
        move.action_post()
        
        self.move_id = move.id
        return move
    
    def _prepare_payment_move_lines(self):
        """Prepare journal entry lines for payment"""
        lines = []
        
        # Credit bank/cash account (payment out)
        lines.append((0, 0, {
            'name': f'Bonus Payment {self.name}',
            'account_id': self.journal_id.default_account_id.id,
            'credit': self.total_amount,
            'debit': 0,
        }))
        
        # Debit farmer payable accounts
        for line in self.payment_line_ids:
            payable_account = line.partner_id.property_account_payable_id
            lines.append((0, 0, {
                'name': f'Bonus payment - {line.partner_id.name}',
                'account_id': payable_account.id,
                'partner_id': line.partner_id.id,
                'debit': line.amount,
                'credit': 0,
            }))
        
        return lines
    
    def _reconcile_bonus_entries(self):
        """Reconcile payment entry with original bonus journal entries"""
        if not self.move_id:
            return
        
        for payment_line in self.payment_line_ids:
            farmer = payment_line.partner_id
            payable_account = farmer.property_account_payable_id
            
            # Get payment move lines for this farmer
            payment_lines = self.move_id.line_ids.filtered(
                lambda l: l.partner_id == farmer and 
                l.account_id == payable_account and 
                l.debit > 0
            )
            
            # Get bonus move lines for this farmer
            bonus_lines = self.env['account.move.line']
            for bonus in payment_line.bonus_ids:
                if bonus.move_id and bonus.move_id.state == 'posted':
                    bonus_move_lines = bonus.move_id.line_ids.filtered(
                        lambda l: l.partner_id == farmer and 
                        l.account_id == payable_account and 
                        l.credit > 0
                    )
                    bonus_lines |= bonus_move_lines
            
            # Reconcile the lines
            all_lines = payment_lines | bonus_lines
            if all_lines and len(all_lines) > 1:
                try:
                    all_lines.reconcile()
                except Exception as e:
                    raise UserError(_(
                        'Failed to reconcile payment with bonus entries for farmer %s: %s'
                    ) % (farmer.name, str(e)))
    
    def _update_bonus_records(self):
        """Update bonus records to paid state"""
        all_bonuses = self.payment_line_ids.mapped('bonus_ids')
        
        all_bonuses.write({
            'state': 'paid',
            'payment_date': self.payment_date,
        })
        
        # Add message to each bonus
        for bonus in all_bonuses:
            bonus.message_post(
                body=_('Bonus paid via payment %s on %s') % (self.name, self.payment_date)
            )
    
    def _check_batch_completion(self):
        """Check if all bonuses in batch are paid and update batch state"""
        if not self.bonus_batch_id:
            return
        
        # Check if any bonuses are still in posted state
        remaining_posted = self.bonus_batch_id.bonus_ids.filtered(
            lambda b: b.state == 'posted'
        )
        
        if not remaining_posted:
            # All bonuses are paid, mark batch as completed
            self.bonus_batch_id.write({'state': 'completed'})
            self.bonus_batch_id.message_post(
                body=_('All bonuses in batch have been paid. Batch marked as completed via payment %s.') % self.name
            )
    
    def action_cancel(self):
        """Cancel the payment"""
        self.ensure_one()
        
        if self.state == 'paid':
            raise UserError(_('Cannot cancel a paid payment.'))
        
        self.state = 'cancelled'
        self.message_post(body=_('Payment cancelled.'))
    
    def action_draft(self):
        """Reset to draft"""
        self.ensure_one()
        
        if self.state == 'paid':
            raise UserError(_('Cannot reset a paid payment to draft.'))
        
        self.state = 'draft'
        self.message_post(body=_('Payment reset to draft.'))
    
    def action_view_journal_entry(self):
        """View payment journal entry"""
        self.ensure_one()
        
        if not self.move_id:
            return {}
        
        return {
            'name': _('Payment Journal Entry'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': self.move_id.id,
            'view_mode': 'form',
            'target': 'current',
        }
    
    def action_view_bonus_batch(self):
        """View related bonus batch"""
        self.ensure_one()
        
        return {
            'name': _('Bonus Batch'),
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.bonus.batch',
            'res_id': self.bonus_batch_id.id,
            'view_mode': 'form',
            'target': 'current',
        }
    
    def action_view_bonuses(self):
        """View all bonuses in this payment"""
        self.ensure_one()
        
        bonus_ids = self.payment_line_ids.mapped('bonus_ids').ids
        
        return {
            'name': _('Paid Bonuses'),
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.bonus',
            'domain': [('id', 'in', bonus_ids)],
            'view_mode': 'list,form',
            'target': 'current',
        }


class BonusPaymentCompanySummary(models.Model):
    """Company-wise bonus payment summary"""
    _name = 'bonus.payment.company.summary'
    _description = 'Bonus Payment Company Summary'
    _order = 'company_id'

    # Basic Information
    payment_id = fields.Many2one(
        'bonus.payment',
        string='Payment',
        required=True,
        ondelete='cascade',
        index=True
    )

    company_id = fields.Many2one(
        'res.company',
        string='Chilling Center',
        required=True,
        help="Chilling center/company"
    )

    # Summary Statistics
    farmer_count = fields.Integer(
        string='Number of Farmers',
        help="Total number of farmers from this chilling center"
    )

    bonus_count = fields.Integer(
        string='Number of Bonuses',
        help="Total number of bonuses from this chilling center"
    )

    # Amount Fields
    total_amount = fields.Monetary(
        string='Total Payment Amount',
        currency_field='currency_id',
        help="Total payment amount for this chilling center"
    )

    total_gross_bonus = fields.Monetary(
        string='Total Gross Bonus',
        currency_field='currency_id',
        help="Total gross bonus amount before deductions"
    )

    total_deductions = fields.Monetary(
        string='Total Deductions',
        currency_field='currency_id',
        help="Total deductions applied"
    )

    total_net_bonus = fields.Monetary(
        string='Total Net Bonus',
        currency_field='currency_id',
        help="Total net bonus amount after deductions"
    )

    # Additional Information
    bonus_periods = fields.Char(
        string='Bonus Periods',
        help="Summary of bonus periods covered"
    )

    # Related Fields
    currency_id = fields.Many2one(
        related='payment_id.currency_id',
        string='Currency',
        readonly=True
    )

    payment_date = fields.Date(
        related='payment_id.payment_date',
        string='Payment Date',
        readonly=True
    )

    def name_get(self):
        """Return meaningful names for company summary"""
        result = []
        for record in self:
            name = f'{record.company_id.name} - {record.total_amount:,.2f} {record.currency_id.symbol or ""}'
            if record.farmer_count:
                name += f' ({record.farmer_count} farmers, {record.bonus_count} bonuses)'
            result.append((record.id, name))
        return result