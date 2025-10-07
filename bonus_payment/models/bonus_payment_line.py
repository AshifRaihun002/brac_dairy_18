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

    # Payment Amount
    amount = fields.Monetary(
        string='Payment Amount',
        currency_field='currency_id',
        required=True,
        help="Total amount to pay to this farmer"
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

    # Related Bonus Records
    bonus_ids = fields.Many2many(
        'farmer.bonus',
        string='Related Bonuses',
        help="Bonus records this payment line covers"
    )

    # Computed Fields
    bonus_count = fields.Integer(
        string='Number of Bonuses',
        compute='_compute_bonus_info',
        store=True
    )

    bonus_periods = fields.Char(
        string='Bonus Periods',
        compute='_compute_bonus_info',
        store=True,
        help="Summary of bonus periods covered"
    )

    total_gross_bonus = fields.Monetary(
        string='Total Gross Bonus',
        currency_field='currency_id',
        compute='_compute_bonus_amounts',
        store=True,
        help="Sum of gross bonus amounts"
    )

    total_net_bonus = fields.Monetary(
        string='Total Net Bonus',
        currency_field='currency_id',
        compute='_compute_bonus_amounts',
        store=True,
        help="Sum of net bonus amounts"
    )

    total_deductions = fields.Monetary(
        string='Total Deductions',
        currency_field='currency_id',
        compute='_compute_bonus_amounts',
        store=True,
        help="Sum of all deductions"
    )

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

    # Journal Entry Information
    has_journal_entries = fields.Boolean(
        string='Has Journal Entries',
        compute='_compute_journal_info',
        store=True,
        help="Indicates if related bonuses have journal entries"
    )

    journal_entries_count = fields.Integer(
        string='Journal Entries Count',
        compute='_compute_journal_info',
        store=True
    )

    payment_type = fields.Selection(
        related='payment_id.payment_type',
        string='Payment Type',
        store=True)

    company_id = fields.Many2one('res.company', string='Chilling Center', store=True, readonly=True)
    bill_id = fields.Many2one('farmer.bill', string='Farmer Bill Ref', store=True, readonly=True)

    @api.depends('bonus_ids')
    def _compute_bonus_info(self):
        """Compute bonus count and period information"""
        for line in self:
            bonuses = line.bonus_ids
            line.bonus_count = len(bonuses)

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
                 'bonus_ids.unpaid_dues_amount')
    def _compute_bonus_amounts(self):
        """Compute bonus amount totals"""
        for line in self:
            bonuses = line.bonus_ids
            line.total_gross_bonus = sum(bonuses.mapped('gross_bonus'))
            line.total_net_bonus = sum(bonuses.mapped('net_bonus'))

            # Calculate total deductions (absence + unpaid dues)
            absence_deductions = sum(bonuses.mapped('absence_deduction'))
            unpaid_dues = sum(bonuses.mapped('unpaid_dues_amount'))
            line.total_deductions = absence_deductions + unpaid_dues

    @api.depends('bonus_ids.move_id')
    def _compute_journal_info(self):
        """Compute journal entry information"""
        for line in self:
            bonuses_with_moves = line.bonus_ids.filtered('move_id')
            line.has_journal_entries = bool(bonuses_with_moves)
            line.journal_entries_count = len(bonuses_with_moves)

    @api.constrains('amount')
    def _check_amount(self):
        """Validate payment amount"""
        for record in self:
            if record.amount <= 0:
                raise ValidationError(_('Payment amount must be greater than zero.'))

    @api.constrains('bonus_ids', 'partner_id')
    def _check_bonus_farmer_consistency(self):
        """Ensure all bonuses belong to the same farmer"""
        for record in self:
            if record.bonus_ids and record.partner_id:
                different_farmers = record.bonus_ids.filtered(
                    lambda b: b.farmer_id != record.partner_id
                )
                if different_farmers:
                    raise ValidationError(_(
                        'All bonuses must belong to the same farmer (%s). '
                        'Found bonuses for different farmers: %s'
                    ) % (
                                              record.partner_id.name,
                                              ', '.join(different_farmers.mapped('farmer_id.name'))
                                          ))

    @api.onchange('bonus_ids')
    def _onchange_bonus_ids(self):
        """Auto-update fields when bonuses are changed"""
        if self.bonus_ids:
            # Set farmer from first bonus
            if not self.partner_id and self.bonus_ids:
                self.partner_id = self.bonus_ids[0].farmer_id

            # Calculate total amount to pay
            total_amount = sum(self.bonus_ids.mapped('amount_to_pay'))
            if total_amount > 0:
                self.amount = total_amount

            # Update description
            if len(self.bonus_ids) == 1:
                bonus = self.bonus_ids[0]
                period = bonus.start_date.strftime('%b %Y') if bonus.start_date else 'Unknown'
                self.description = f'Bonus payment for {period}'
            else:
                periods = set()
                for bonus in self.bonus_ids:
                    if bonus.start_date:
                        periods.add(bonus.start_date.strftime('%b %Y'))

                if len(periods) <= 2:
                    period_str = ', '.join(sorted(periods))
                else:
                    period_list = sorted(periods)
                    period_str = ', '.join(period_list[:2]) + f' (+{len(periods) - 2} more)'

                self.description = f'Bonus payment for {period_str} - {len(self.bonus_ids)} bonuses'

    display_name = fields.Char(
        string='Display Name',
        compute='_compute_display_name',
        store=True
    )

    @api.depends('partner_id', 'amount', 'currency_id', 'bonus_count')
    def _compute_display_name(self):
        """Compute meaningful display names for payment lines"""
        for record in self:
            if record.partner_id:
                name = f'{record.partner_id.name} - {record.amount:,.2f} {record.currency_id.symbol or ""}'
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

    def action_view_journal_entries(self):
        """View journal entries for related bonuses"""
        self.ensure_one()

        journal_entries = self.bonus_ids.mapped('move_id').filtered('id')

        if not journal_entries:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('No Journal Entries'),
                    'message': _('No journal entries found for the bonuses in this payment line.'),
                    'type': 'warning',
                }
            }

        return {
            'name': _('Journal Entries - %s') % self.partner_id.name,
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'domain': [('id', 'in', journal_entries.ids)],
            'view_mode': 'list,form',
            'target': 'current',
        }

    def action_validate_amounts(self):
        """Validate that payment amount matches bonus amounts"""
        self.ensure_one()

        if not self.bonus_ids:
            raise ValidationError(_('No bonuses linked to this payment line.'))

        expected_amount = sum(self.bonus_ids.mapped('amount_to_pay'))

        if abs(self.amount - expected_amount) > 0.01:  # Allow for small rounding differences
            raise ValidationError(_(
                'Payment amount (%.2f) does not match expected amount (%.2f) from bonuses.\n'
                'Please check the bonus amounts or adjust the payment amount.'
            ) % (self.amount, expected_amount))

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Amount Validated'),
                'message': _('Payment amount matches the bonus amounts correctly.'),
                'type': 'success',
            }
        }
