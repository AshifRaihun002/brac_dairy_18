# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError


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
    
    # Bonus Period Selection
    bonus_time_range_id = fields.Many2one(
        'bonus.time.range',
        string='Bonus Period',
        tracking=True,
        readonly=False,
        help="Select bonus period to filter bonus batches"
    )

    # Bonus Batch Integration
    bonus_batch_ids = fields.Many2many(
        'farmer.bonus.batch',
        'payment_batch_rel',  # relation table name
        'payment_id',         # column referring to bonus.payment
        'batch_id',           # column referring to farmer.bonus.batch
        string='Bonus Batches',
        domain="[('state', 'in', ['posted', 'completed'] if state == 'paid' else ['posted']), "
               "'|', ('bonus_time_range_id', '=', False), ('bonus_time_range_id', '=', bonus_time_range_id)]",
        tracking=True,
        readonly=False,  # Allow editing even after loading
        help="Select posted bonus batches for the selected period. Completed batches are visible after payment is processed."
    )

    batch_states = fields.Char(
        string='Batch States',
        compute='_compute_batch_info',
        store=True,
        help="Summary of all batch states"
    )
    
    batch_names = fields.Char(
        string='Batch Names',
        compute='_compute_batch_info',
        store=True,
        help="Summary of all batch names"
    )

    payment_type = fields.Selection([
        ('bill', 'Bill Payment'),
        ('bonus', 'Bonus Payment')
    ], string='Payment Type', default='bonus')
    
    # Company and Currency
    company_id = fields.Many2one(
        'res.company',
        string='Payment Cost Center',
        required=True,
        default=lambda self: self.env.company,
        readonly=True,
    )

    company_ids = fields.Many2many(
        'res.company',
        string='Chilling Centers',
        compute='_compute_company_ids',
        store=True,
        readonly=False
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
        readonly=False,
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

    bill_id = fields.Many2one(
        'farmer.bill',
        string='Farmer Bill reference',
        readonly=True,
    )

    bill_ids = fields.Many2many(
        'farmer.bill',
        string='Farmer Bills',
        readonly=True,
    )

    payment_move_ids = fields.One2many(
        'account.move',
        'farmer_payment_id',
        string='Payment Journal Entries',
        readonly=True,
    )

    payment_move_count = fields.Integer(
        string='Number of Payment Journal Entries',
        compute='_compute_payment_move_count',
        store=True
    )
    payment_line_count = fields.Integer(
        string='Number of Payment Lines',
        compute='_compute_payment_line_count',
        store=True
    )

    def action_print_bank_advice(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'bonus.payment.bank.advice.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_payment_id': self.id},
        }

    @api.onchange('bonus_time_range_id')
    def _onchange_bonus_time_range_id(self):
        """Clear bonus batches when bonus period changes"""
        if self.bonus_time_range_id:
            # Clear existing bonus batch selection when period changes
            self.bonus_batch_ids = [(5, 0, 0)]

    @api.depends('payment_line_ids')
    def _compute_payment_line_count(self):
        for record in self:
            record.payment_line_count = len(record.payment_line_ids) if record.payment_line_ids else 0

    def action_view_payment_lines(self):
        self.ensure_one()
        return {
            'name': 'Payment List',
            'view_type': 'form',
            'view_mode': 'list',
            'res_model': 'bonus.payment.line',
            'type': 'ir.actions.act_window',
            'domain': [('id', 'in', self.payment_line_ids.ids)],
        }

    @api.depends('payment_move_ids')
    def _compute_payment_move_count(self):
        for record in self:
            record.payment_move_count = len(record.payment_move_ids) if record.payment_move_ids else 0

    def action_view_payment_moves(self):
        self.ensure_one()
        return {
            'name': 'Payment Journal Entries',
            'view_type': 'form',
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'type': 'ir.actions.act_window',
            'domain': [('id', 'in', self.payment_move_ids.ids)],
        }
    
    @api.depends('bonus_batch_ids.state', 'bonus_batch_ids.name')
    def _compute_batch_info(self):
        """Compute batch states and names summary"""
        for record in self:
            if record.bonus_batch_ids:
                states = list(set(record.bonus_batch_ids.mapped('state')))
                names = record.bonus_batch_ids.mapped('name')
                
                # Format states
                if len(states) == 1:
                    record.batch_states = states[0].title()
                else:
                    record.batch_states = f"{len(states)} different states"
                
                # Format names
                if len(names) <= 3:
                    record.batch_names = ', '.join(names)
                else:
                    record.batch_names = f"{', '.join(names[:3])} (+{len(names) - 3} more)"
            else:
                record.batch_states = ''
                record.batch_names = ''

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('bonus.payment') or _('New')
        return super(BonusPayment, self).create(vals_list)
    
    @api.depends('bonus_batch_ids', 'bonus_batch_ids.chilling_center_ids')
    def _compute_company_ids(self):
        """Load chilling centers from selected bonus batches"""
        for record in self:
            if record.bonus_batch_ids:
                # Get all unique chilling centers from selected batches
                chilling_centers = record.bonus_batch_ids.mapped('chilling_center_ids')
                record.company_ids = [(6, 0, chilling_centers.ids)]
            else:
                record.company_ids = [(5, 0, 0)]  # Clear the field

    @api.depends('payment_line_ids.amount', 'payment_line_ids.bonus_count')
    def _compute_payment_totals(self):
        for record in self:
            record.total_amount = sum(line.amount for line in record.payment_line_ids)
            record.farmer_count = len(record.payment_line_ids.mapped('partner_id'))
            # Fix: Sum the bonus counts from each payment line instead of counting mapped bonus_ids
            record.bonus_count = sum(line.bonus_count for line in record.payment_line_ids)

    @api.depends('payment_line_ids.company_id', 'payment_line_ids.amount', 'payment_line_ids.bonus_ids')
    def _compute_company_summary(self):
        """Compute company-wise payment summary - smart update to avoid resetting manual changes"""
        for record in self:
            if not record.payment_line_ids:
                # Only clear if there are no payment lines
                if record.company_summary_ids:
                    record.company_summary_ids.unlink()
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
            
            # Get existing summary records
            existing_summaries = {s.company_id.id: s for s in record.company_summary_ids}
            companies_to_keep = set(company_groups.keys())
            existing_companies = set(existing_summaries.keys())
            
            # Delete summaries for companies no longer in payment lines
            companies_to_delete = existing_companies - companies_to_keep
            if companies_to_delete:
                summaries_to_delete = record.company_summary_ids.filtered(
                    lambda s: s.company_id.id in companies_to_delete
                )
                summaries_to_delete.unlink()
            
            # Update or create summary records
            for company_id, company_data in company_groups.items():
                company = company_data['company']
                farmer_count = len(set(line.partner_id.id for line in company_data['lines']))
                
                # Format periods
                periods = sorted(company_data['bonus_periods'])
                if len(periods) <= 3:
                    periods_str = ', '.join(periods)
                else:
                    periods_str = ', '.join(periods[:3]) + f' (+{len(periods) - 3} more)'
                
                summary_vals = {
                    'company_id': company.id,
                    'farmer_count': farmer_count,
                    'bonus_count': company_data['bonus_count'],
                    'total_amount': company_data['total_amount'],
                    'total_gross_bonus': company_data['total_gross_bonus'],
                    'total_deductions': company_data['total_deductions'],
                    'total_net_bonus': company_data['total_net_bonus'],
                    'bonus_periods': periods_str,
                }
                
                # Update existing or create new
                if company_id in existing_summaries:
                    existing_summaries[company_id].write(summary_vals)
                else:
                    self.env['bonus.payment.company.summary'].create({
                        **summary_vals,
                        'payment_id': record.id,
                    })
    
    @api.depends('move_id', 'payment_line_ids.batch_line_id.move_id')
    def _compute_reconciliation_info(self):
        """Count reconciled journal entries from batch lines"""
        for record in self:
            if not record.move_id:
                record.reconciled_entries_count = 0
                continue
                
            # Count reconciled journal entries from batch lines
            batch_line_moves = record.payment_line_ids.mapped('batch_line_id.move_id')
            reconciled_count = 0
            
            for batch_move in batch_line_moves:
                if batch_move and batch_move.line_ids.filtered('reconciled'):
                    reconciled_count += 1
                    
            record.reconciled_entries_count = reconciled_count
    
    @api.onchange('bonus_batch_ids')
    def _onchange_bonus_batch_ids(self):
        """Load payment lines when batches are selected"""
        if self.bonus_batch_ids:
            # Clear existing lines first
            self.payment_line_ids = [(5, 0, 0)]
            # Don't call _load_batch_payment_lines directly in onchange
            # Just show a message to user to click Load Batch Lines button
    
    def _load_batch_payment_lines(self):
        """Load payment lines from selected bonus batches"""
        if not self.bonus_batch_ids:
            return
        
        # Clear existing lines - now allowed for draft/confirmed payments
        if self.payment_line_ids:
            self.payment_line_ids.unlink()
        
        # Get batch lines with posted journal entries and due amount > 0 from all selected batches
        all_batch_lines = self.env['farmer.bonus.batch.line']
        for batch in self.bonus_batch_ids:
            batch_lines = batch.batch_line_ids.filtered(
                lambda l: l.due_amount > 0 and l.move_id and l.move_id.state == 'posted'
            )
            all_batch_lines |= batch_lines
        
        if not all_batch_lines:
            batch_names = ', '.join(self.bonus_batch_ids.mapped('name'))
            raise UserError(_(
                'No batch lines with outstanding due amounts found in batches "%s".\n'
                'Please ensure the batches have been posted and contain batch lines with remaining amounts to pay.'
            ) % batch_names)
        
        # Create separate payment lines for each batch line (DO NOT merge farmers)
        lines = []
        sequence = 1
        for batch_line in all_batch_lines:
            farmer = batch_line.farmer_id
            batch = batch_line.batch_id

            # Use the bonus periods from batch line (already computed)
            period_description = batch_line.bonus_periods or 'Multiple periods'
            
            # For initial payment (paid_amount == 0), use full paying_amount
            # For subsequent payments, use only the due_amount
            if batch_line.paid_amount == 0:
                # First payment - use full amount
                actual_amount = batch_line.paying_amount
                amount = batch_line.paying_amount
                description = f'Bonus payment for {period_description} - {batch_line.bonus_count} bonuses from batch: {batch.name}'
            else:
                # Subsequent payment - use only due amount
                actual_amount = batch_line.due_amount
                amount = batch_line.due_amount
                description = f'Remaining bonus payment for {period_description} - {batch_line.bonus_count} bonuses from batch: {batch.name} (Paid: {batch_line.paid_amount:.2f}, Due: {batch_line.due_amount:.2f})'
            
            lines.append((0, 0, {
                'sequence': sequence,
                'partner_id': farmer.id,
                'company_id': batch_line.chilling_center_id.id if batch_line.chilling_center_id else farmer.company_id.id,
                'batch_line_id': batch_line.id,  # Link to the specific batch line
                'batch_line_ids': [(6, 0, [batch_line.id])],  # Link to this batch line only
                'actual_amount': actual_amount,
                'amount': amount,
                'description': description,
            }))
            sequence += 1
        
        self.payment_line_ids = lines
        
        # Set description
        batch_names = ', '.join(self.bonus_batch_ids.mapped('name'))
        total_due = sum(all_batch_lines.mapped('due_amount'))
        self.description = f'Payment for bonus batches [{batch_names}] - {len(all_batch_lines)} batch lines (Total Due: {total_due:,.2f})'

    def action_load_batch_lines(self):
        """Manual action to reload batch payment lines"""
        self.ensure_one()
        if self.state == 'paid':
            raise UserError(_('Payment lines cannot be reloaded after payment is processed.'))
        
        if not self.bonus_batch_ids:
            raise UserError(_('Please select bonus batches first.'))
        
        self._load_batch_payment_lines()
        
        # Reset state to draft if it was confirmed and we're reloading
        if self.state == 'confirmed':
            self.state = 'draft'
            self.message_post(body=_('Payment reset to draft due to batch lines reload.'))
        
        batch_names = ', '.join(self.bonus_batch_ids.mapped('name'))
        # return {
        #     'type': 'ir.actions.client',
        #     'tag': 'display_notification',
        #     'params': {
        #         'title': _('Payment Lines Loaded'),
        #         'message': _('Successfully loaded %d payment lines for %d batch lines from batches: %s') % (
        #             len(self.payment_line_ids), len(self.payment_line_ids), batch_names
        #         ),
        #         'type': 'success',
        #         'sticky': False,
        #     }
        # }
    
    def action_confirm(self):
        """Confirm the payment"""
        self.ensure_one()
        
        if not self.payment_line_ids:
            raise UserError(_('Please load payment lines before confirming.'))
        
        if self.total_amount <= 0:
            raise UserError(_('Total payment amount must be greater than zero.'))

        if self.payment_type == 'bonus':
            # Check batch lines instead of individual bonuses
            if not self.bonus_batch_ids:
                raise UserError(_('Bonus batches are required for bonus payments.'))

        if not self.journal_id:
            raise UserError(_('Please select a journal for the payment!'))

            # Verify batch lines still have posted journal entries
            invalid_lines = self.payment_line_ids.filtered(
                lambda line: not line.partner_id or line.amount <= 0
            )

            if invalid_lines:
                raise UserError(_(
                    'Some payment lines are invalid (missing farmer or zero amount).\n'
                    'Please reload the payment lines.'
                ))

            # Check if batch lines still have posted journal entries
            batch_lines_without_moves = []
            for payment_line in self.payment_line_ids:
                # Find corresponding batch lines in all selected batches
                all_batch_lines = self.bonus_batch_ids.mapped('batch_line_ids')
                batch_lines = all_batch_lines.filtered(
                    lambda bl: bl.farmer_id == payment_line.partner_id
                )
                
                # Check if any batch line has no posted move
                lines_without_moves = batch_lines.filtered(
                    lambda bl: not bl.move_id or bl.move_id.state != 'posted'
                )
                
                if lines_without_moves or not batch_lines:
                    batch_lines_without_moves.append(payment_line.partner_id.name)

            if batch_lines_without_moves:
                raise UserError(_(
                    'Some batch lines no longer have posted journal entries:\n%s\n'
                    'Please reload the payment lines.'
                ) % '\n'.join(batch_lines_without_moves))

        batch_names = ', '.join(self.bonus_batch_ids.mapped('name')) if self.bonus_batch_ids else ''
        self.state = 'confirmed'
        self.message_post(body=_('Payment confirmed for batches: %s.') % batch_names if batch_names else _('Payment confirmed.'))

    def action_pay(self):
        self.ensure_one()

        if self.state != 'confirmed':
            raise UserError(_('Only confirmed payments can be processed.'))

        # Bonus payment logic - SAME AS BILL PAYMENT
        if self.payment_type == 'bonus':
            if not self.payment_line_ids:
                raise UserError(_("No payment lines found!"))

            companies = {}
            for line in self.payment_line_ids:
                comp = line.company_id
                if not comp:
                    raise UserError(_("Missing company on payment line for farmer %s") % line.partner_id.name)
                if comp.id not in companies:
                    companies[comp.id] = {
                        "company": comp,
                        "total": 0.0,
                        "lines": []
                    }
                companies[comp.id]["total"] += line.amount
                companies[comp.id]["lines"].append(line)

            head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)
            if not head_office or not head_office.current_account_id:
                raise UserError(_("Please configure Head Office and its current account!"))

            main_company = self.company_id
            main_journal = self.journal_id
            
            # Use bonus batch names instead of bill reference
            batch_names = ', '.join(self.bonus_batch_ids.mapped('name')) if self.bonus_batch_ids else 'Bonus'
            
            move_vals = {
                "journal_id": main_journal.id,
                "date": self.payment_date,
                "ref": f"Bonus Payment {self.name} - Batches: {batch_names}",
                "company_id": main_company.id,
                "move_type": "entry",
                "line_ids": [],
                'farmer_payment_id': self.id
            }

            total_transfer_to_HO = 0.0

            for comp_id, data in companies.items():
                comp = data["company"]
                total_amt = data["total"]

                if comp.id == main_company.id:
                    move_vals["line_ids"].append((0, 0, {
                        "account_id": main_journal.default_account_id.id,
                        "credit": total_amt,
                        "debit": 0,
                        "company_id": main_company.id,
                        "name": f"Bonus payment to farmers of {comp.name}",
                        'farmer_payment_id': self.id
                    }))
                    for pline in data["lines"]:
                        move_vals["line_ids"].append((0, 0, {
                            "account_id": pline.partner_id.property_account_payable_id.id,
                            "partner_id": pline.partner_id.id,
                            "debit": pline.amount,
                            "credit": 0,
                            "company_id": main_company.id,
                            "name": f"Bonus payment to {pline.partner_id.name}",
                            'farmer_payment_id': self.id
                        }))
                else:
                    total_transfer_to_HO += total_amt

            if total_transfer_to_HO:
                move_vals["line_ids"].append((0, 0, {
                    "account_id": head_office.current_account_id.id,
                    "debit": total_transfer_to_HO,
                    "credit": 0,
                    "company_id": main_company.id,
                    "name": f"Transfer to Head Office for other companies",
                    'farmer_payment_id': self.id
                }))
                move_vals["line_ids"].append((0, 0, {
                    "account_id": main_journal.default_account_id.id,
                    "credit": total_transfer_to_HO,
                    "debit": 0,
                    "company_id": main_company.id,
                    "name": f"Payment out for other companies",
                    'farmer_payment_id': self.id
                }))

            main_move = self.env["account.move"].sudo().create(move_vals)
            main_move.action_post()

            for comp_id, data in companies.items():
                comp = data["company"]
                if comp.id == main_company.id:
                    continue

                if not comp.current_account_id:
                    raise UserError(_("Please configure current account for %s") % comp.name)

                # Use bonus journal if configured, otherwise use bill journal
                comp_journal = comp.collection_bonus_journal_id if hasattr(comp, 'collection_bonus_journal_id') and comp.collection_bonus_journal_id else comp.farmer_bill_journal_id
                
                comp_move_vals = {
                    "journal_id": comp_journal.id,
                    "date": self.payment_date,
                    "ref": f"Bonus Payment {self.name} - {batch_names} ({comp.name})",
                    "company_id": comp.id,
                    "move_type": "entry",
                    'farmer_payment_id': self.id,
                    "line_ids": [],
                }

                comp_move_vals["line_ids"].append((0, 0, {
                    "account_id": head_office.current_account_id.id,
                    "credit": data["total"],
                    "debit": 0,
                    "company_id": comp.id,
                    "name": f"Transfer from Head Office",
                    'farmer_payment_id': self.id
                }))

                for pline in data["lines"]:
                    comp_move_vals["line_ids"].append((0, 0, {
                        "account_id": pline.partner_id.property_account_payable_id.id,
                        "partner_id": pline.partner_id.id,
                        "debit": pline.amount,
                        "credit": 0,
                        "company_id": comp.id,
                        "name": f"Bonus payment to {pline.partner_id.name}",
                        'farmer_payment_id': self.id
                    }))

                comp_move = self.env["account.move"].sudo().create(comp_move_vals)
                comp_move.action_post()

            # Head Office journal for bonus
            ho_journal = head_office.collection_bonus_journal_id if hasattr(head_office, 'collection_bonus_journal_id') and head_office.collection_bonus_journal_id else head_office.farmer_bill_journal_id
            
            ho_move_vals = {
                "journal_id": ho_journal.id,
                "date": self.payment_date,
                "ref": f"Head Office settlement {self.name} - Bonus",
                "company_id": head_office.id,
                "move_type": "entry",
                'farmer_payment_id': self.id,
                "line_ids": [],
            }

            for comp_id, data in companies.items():
                comp = data["company"]
                if comp.id == main_company.id:
                    ho_move_vals["line_ids"].append((0, 0, {
                        "account_id": comp.current_account_id.id,
                        "credit": sum([d["total"] for cid, d in companies.items() if cid != main_company.id]),
                        "debit": 0,
                        "company_id": head_office.id,
                        "name": f"Settlement with {comp.name}",
                        'farmer_payment_id': self.id
                    }))
                else:
                    ho_move_vals["line_ids"].append((0, 0, {
                        "account_id": comp.current_account_id.id,
                        "debit": data["total"],
                        "credit": 0,
                        "company_id": head_office.id,
                        "name": f"Settlement with {comp.name}",
                        'farmer_payment_id': self.id
                    }))

            ho_move = self.env["account.move"].sudo().create(ho_move_vals)
            ho_move.action_post()

            # Update bonus records and batch lines
            self._update_bonus_records()
            self._check_batch_completion()
            
            self.state = 'paid'
            self.reconciled = True
            self.message_post(
                body=_('Bonus Payment processed successfully. %d bonuses updated to paid status. Batches: %s') % (self.bonus_count, batch_names)
            )
            return

        # Bill payment logic
        if self.payment_type == 'bill':
            if not self.payment_line_ids:
                raise UserError(_("No payment lines found!"))

            companies = {}
            for line in self.payment_line_ids:
                comp = line.company_id
                if not comp:
                    raise UserError(_("Missing company on payment line for farmer %s") % line.partner_id.name)
                if comp.id not in companies:
                    companies[comp.id] = {
                        "company": comp,
                        "total": 0.0,
                        "lines": []
                    }
                companies[comp.id]["total"] += line.amount
                companies[comp.id]["lines"].append(line)

            head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)
            if not head_office or not head_office.current_account_id:
                raise UserError(_("Please configure Head Office and its current account!"))

            main_company = self.company_id
            main_journal = self.journal_id
            move_vals = {
                "journal_id": main_journal.id,
                "date": self.payment_date,
                "ref": f"Bill Payment {self.name} for {main_company.name}",
                "company_id": main_company.id,
                "move_type": "entry",
                "line_ids": [],
                'farmer_payment_id': self.id
            }

            total_transfer_to_HO = 0.0

            for comp_id, data in companies.items():
                comp = data["company"]
                total_amt = data["total"]

                if comp.id == main_company.id:
                    move_vals["line_ids"].append((0, 0, {
                        "account_id": main_journal.default_account_id.id,
                        "credit": total_amt,
                        "debit": 0,
                        "company_id": main_company.id,
                        "name": f"Payment to farmers of {comp.name}",
                        'farmer_payment_id': self.id
                    }))
                    for pline in data["lines"]:
                        move_vals["line_ids"].append((0, 0, {
                            "account_id": pline.partner_id.property_account_payable_id.id,
                            "partner_id": pline.partner_id.id,
                            "debit": pline.amount,
                            "credit": 0,
                            "company_id": main_company.id,
                            "name": f"Bill payment to {pline.partner_id.name}",
                            'farmer_payment_id': self.id
                        }))
                else:
                    total_transfer_to_HO += total_amt

            if total_transfer_to_HO:
                move_vals["line_ids"].append((0, 0, {
                    "account_id": head_office.current_account_id.id,
                    "debit": total_transfer_to_HO,
                    "credit": 0,
                    "company_id": main_company.id,
                    "name": f"Transfer to Head Office for other companies",
                    'farmer_payment_id': self.id
                }))
                move_vals["line_ids"].append((0, 0, {
                    "account_id": main_journal.default_account_id.id,
                    "credit": total_transfer_to_HO,
                    "debit": 0,
                    "company_id": main_company.id,
                    "name": f"Payment out for other companies",
                    'farmer_payment_id': self.id
                }))

            main_move = self.env["account.move"].sudo().create(move_vals)
            main_move.action_post()

            for comp_id, data in companies.items():
                comp = data["company"]
                if comp.id == main_company.id:
                    continue

                if not comp.current_account_id:
                    raise UserError(_("Please configure current account for %s") % comp.name)

                comp_move_vals = {
                    "journal_id": comp.farmer_bill_journal_id.id,
                    "date": self.payment_date,
                    "ref": f"Bill Payment {self.name} ({comp.name})",
                    "company_id": comp.id,
                    "move_type": "entry",
                    'farmer_payment_id': self.id,
                    "line_ids": [],
                }

                comp_move_vals["line_ids"].append((0, 0, {
                    "account_id": head_office.current_account_id.id,
                    "credit": data["total"],
                    "debit": 0,
                    "company_id": comp.id,
                    "name": f"Transfer from Head Office",
                    'farmer_payment_id': self.id
                }))

                for pline in data["lines"]:
                    comp_move_vals["line_ids"].append((0, 0, {
                        "account_id": pline.partner_id.property_account_payable_id.id,
                        "partner_id": pline.partner_id.id,
                        "debit": pline.amount,
                        "credit": 0,
                        "company_id": comp.id,
                        "name": f"Bill payment to {pline.partner_id.name}",
                        'farmer_payment_id': self.id
                    }))

                comp_move = self.env["account.move"].sudo().create(comp_move_vals)
                comp_move.action_post()

            ho_move_vals = {
                "journal_id": head_office.farmer_bill_journal_id.id,
                "date": self.payment_date,
                "ref": f"Head Office settlement {self.name}",
                "company_id": head_office.id,
                "move_type": "entry",
                'farmer_payment_id': self.id,
                "line_ids": [],
            }

            for comp_id, data in companies.items():
                comp = data["company"]
                if comp.id == main_company.id:
                    ho_move_vals["line_ids"].append((0, 0, {
                        "account_id": comp.current_account_id.id,
                        "credit": sum([d["total"] for cid, d in companies.items() if cid != main_company.id]),
                        "debit": 0,
                        "company_id": head_office.id,
                        "name": f"Settlement with {comp.name}",
                        'farmer_payment_id': self.id
                    }))
                else:
                    ho_move_vals["line_ids"].append((0, 0, {
                        "account_id": comp.current_account_id.id,
                        "debit": data["total"],
                        "credit": 0,
                        "company_id": head_office.id,
                        "name": f"Settlement with {comp.name}",
                        'farmer_payment_id': self.id
                    }))

            ho_move = self.env["account.move"].sudo().create(ho_move_vals)
            ho_move.action_post()

            if self.bill_ids:
                for bill in self.bill_ids:
                    bill.state = "paid"

            self.message_post(body=_("Bill Payment processed successfully for %s") % self.name)

        self.state = "paid"

    # OLD METHODS - NO LONGER USED (Using bill payment logic instead)
    # Kept for reference but can be removed in future
    def _create_payment_journal_entry(self):
        """DEPRECATED: Create the payment journal entry - Now using bill payment logic"""
        # This method is no longer used - payment entries are created in action_pay()
        # using the same multi-company logic as bill payments
        pass
    
    def _prepare_payment_move_lines(self):
        """DEPRECATED: Prepare journal entry lines for payment"""
        # No longer used
        pass
    
    def _reconcile_bonus_entries(self):
        """DEPRECATED: Reconcile payment entry with batch line journal entries"""
        # Reconciliation now happens automatically through the multi-company journal entries
        # created in action_pay() method
        pass
    
    def _update_bonus_records(self):
        """Update bonus records to paid state and update batch line due amounts"""
        # Update batch line paid amounts first
        for payment_line in self.payment_line_ids:
            if payment_line.batch_line_id and payment_line.amount > 0:
                payment_line.batch_line_id.update_paid_amount(payment_line.amount)
        
        # Get all bonuses from payment lines
        all_bonuses = self.payment_line_ids.mapped('bonus_ids')
        
        # Update bonuses to paid only if their batch line is fully paid
        # This allows partial payments without marking bonuses as fully paid
        bonuses_to_mark_paid = self.env['farmer.bonus']
        for payment_line in self.payment_line_ids:
            if payment_line.batch_line_id:
                # If batch line is fully paid (due_amount == 0), mark all its bonuses as paid
                if payment_line.batch_line_id.due_amount <= 0:
                    bonuses_to_mark_paid |= payment_line.batch_line_id.bonus_ids
        
        # Mark bonuses as paid
        if bonuses_to_mark_paid:
            bonuses_to_mark_paid.write({
                'state': 'paid',
                'payment_date': self.payment_date,
            })
            
            # Add message to each bonus
            for bonus in bonuses_to_mark_paid:
                bonus.message_post(
                    body=_('Bonus fully paid via payment %s on %s') % (self.name, self.payment_date)
                )
    
    def _check_batch_completion(self):
        """Check if all bonuses in batches are paid and update batch states"""
        if not self.bonus_batch_ids:
            return
        
        for batch in self.bonus_batch_ids:
            # Check if all batch lines have been fully paid (due_amount == 0)
            unpaid_batch_lines = batch.batch_line_ids.filtered(
                lambda bl: bl.due_amount > 0
            )
            
            if not unpaid_batch_lines:
                # All batch lines are fully paid, mark batch as completed
                batch.write({'state': 'completed'})
                batch.message_post(
                    body=_('All bonuses in batch have been fully paid. Batch marked as completed via payment %s.') % self.name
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
        """View payment journal entries (same as action_view_payment_moves)"""
        self.ensure_one()
        
        # Use payment_move_ids instead of old move_id field
        if not self.payment_move_ids:
            # Fallback to old move_id if it exists (for backward compatibility)
            if self.move_id:
                return {
                    'name': _('Payment Journal Entry'),
                    'type': 'ir.actions.act_window',
                    'res_model': 'account.move',
                    'res_id': self.move_id.id,
                    'view_mode': 'form',
                    'target': 'current',
                }
            return {}
        
        # If multiple entries, show list view
        if len(self.payment_move_ids) > 1:
            return {
                'name': _('Payment Journal Entries'),
                'type': 'ir.actions.act_window',
                'res_model': 'account.move',
                'domain': [('id', 'in', self.payment_move_ids.ids)],
                'view_mode': 'list,form',
                'target': 'current',
            }
        else:
            # Single entry, open form view
            return {
                'name': _('Payment Journal Entry'),
                'type': 'ir.actions.act_window',
                'res_model': 'account.move',
                'res_id': self.payment_move_ids[0].id,
                'view_mode': 'form',
                'target': 'current',
            }
    
    def action_view_bonus_batch(self):
        """View related bonus batches"""
        self.ensure_one()
        
        if not self.bonus_batch_ids:
            return {}
        
        if len(self.bonus_batch_ids) == 1:
            return {
                'name': _('Bonus Batch'),
                'type': 'ir.actions.act_window',
                'res_model': 'farmer.bonus.batch',
                'res_id': self.bonus_batch_ids[0].id,
                'view_mode': 'form',
                'target': 'current',
            }
        else:
            return {
                'name': _('Bonus Batches'),
                'type': 'ir.actions.act_window',
                'res_model': 'farmer.bonus.batch',
                'domain': [('id', 'in', self.bonus_batch_ids.ids)],
                'view_mode': 'list,form',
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
    #
    # def action_view_farmers(self):
    #     """View all farmers in this payment"""
    #     self.ensure_one()
    #
    #     # Get unique farmer IDs from payment lines
    #     farmer_ids = self.payment_line_ids.mapped('partner_id').ids
    #
    #     return {
    #         'name': _('Farmers in Payment %s') % self.name,
    #         'type': 'ir.actions.act_window',
    #         'res_model': 'res.partner',
    #         'domain': [('id', 'in', farmer_ids)],
    #         'view_mode': 'list,form',
    #         'target': 'current',
    #         'context': {'default_is_company': False},
    #     }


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

    display_name = fields.Char(
        string='Display Name',
        compute='_compute_display_name',
        store=False
    )

    @api.depends('company_id', 'total_amount', 'currency_id', 'farmer_count', 'bonus_count')
    def _compute_display_name(self):
        """Compute display name for company summary"""
        for record in self:
            name = f'{record.company_id.name} - {record.total_amount:,.2f} {record.currency_id.symbol or ""}'
            if record.farmer_count:
                name += f' ({record.farmer_count} farmers, {record.bonus_count} bonuses)'
            record.display_name = name


class AccountMove(models.Model):
    _inherit = 'account.move'

    farmer_payment_id = fields.Many2one('bonus.payment', string='Payment')
    farmer_payment_type = fields.Selection([
        ('bill', 'Bill Payment'),
        ('bonus', 'Bonus Payment')
    ], string='Payment Type', related='farmer_payment_id.payment_type', store=True)


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    farmer_payment_id = fields.Many2one('bonus.payment', string='Payment')

