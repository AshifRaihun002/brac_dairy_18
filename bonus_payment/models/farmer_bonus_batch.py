# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class FarmerBonusBatch(models.Model):
    """Inherit Farmer Bonus Batch to add payment creation functionality"""
    _inherit = 'farmer.bonus.batch'

    # Payment Status
    payment_ids = fields.Many2many(
        'bonus.payment',
        'payment_batch_rel',
        'batch_id',
        'payment_id',
        string='Bonus Payments',
        readonly=True,
        help="Payments that include this batch"
    )
    
    payment_count = fields.Integer(
        string='Payment Count',
        compute='_compute_payment_count',
        store=True
    )
    
    has_payments = fields.Boolean(
        string='Has Payments',
        compute='_compute_payment_count',
        store=True
    )

    @api.depends('payment_ids')
    def _compute_payment_count(self):
        for record in self:
            # Find payments that include this batch
            payments = self.env['bonus.payment'].search([
                ('bonus_batch_ids', 'in', record.id)
            ])
            record.payment_count = len(payments)
            record.has_payments = bool(payments)
            # Update the computed field for consistency
            record.payment_ids = payments

    def action_create_payment(self):
        """Create a bonus payment from this batch"""
        self.ensure_one()
        
        # Validate batch state
        if self.state != 'posted':
            raise UserError(_(
                'Only posted batches can be used to create payments. '
                'Current batch state: %s'
            ) % dict(self._fields['state'].selection)[self.state])
        
        # Check if this batch already has draft or confirmed payments
        existing_draft_payments = self.env['bonus.payment'].search([
            ('bonus_batch_ids', 'in', self.id),
            ('state', 'in', ['draft', 'confirmed']),
        ])

        if existing_draft_payments:
            # Found existing draft/confirmed payment - show warning
            payment_names = ', '.join(existing_draft_payments.mapped('name'))

            if len(existing_draft_payments) == 1:
                message = _(
                    "This batch '%s' is already included in an existing draft/confirmed payment: %s.\n\n"
                    "Please complete or cancel the existing payment before creating a new one."
                ) % (self.name, payment_names)
            else:
                message = _(
                    "This batch '%s' is already included in multiple draft/confirmed payments: %s.\n\n"
                    "Please complete or cancel existing payments before creating new ones."
                ) % (self.name, payment_names)

            # Show warning notification
            raise UserError(message)

        # Check if batch lines exist and have posted journal entries
        eligible_batch_lines = self.batch_line_ids.filtered(
            lambda l: l.paying_amount > 0 and l.move_id and l.move_id.state == 'posted'
        )
        
        if not eligible_batch_lines:
            raise UserError(_(
                'No eligible batch lines found for payment creation.\n'
                'Batch lines must have:\n'
                '- Paying amount > 0\n'
                '- Posted journal entries\n\n'
                'Please ensure the batch has been properly processed and posted.'
            ))
        
        # Prepare payment values
        payment_vals = {
            'bonus_batch_ids': [(6, 0, [self.id])],  # Use Many2many format
            'bonus_time_range_id': self.bonus_time_range_id.id if self.bonus_time_range_id else False,
            'payment_type': 'bonus',
            'payment_date': fields.Date.context_today(self),
            'description': f'Payment for bonus batch {self.name}',
        }
        
        # Create the bonus payment
        payment = self.env['bonus.payment'].create(payment_vals)
        
        # Load batch payment lines automatically
        payment._load_batch_payment_lines()
        
        # Post message in batch chatter
        self.message_post(
            body=_('Bonus payment %s created with %d payment lines for %d batch lines.') % (
                payment.name,
                len(payment.payment_line_ids),
                len(eligible_batch_lines)
            ),
            message_type='notification'
        )
        
        # Return action to open the payment
        return {
            'name': _('Bonus Payment - %s') % self.name,
            'type': 'ir.actions.act_window',
            'res_model': 'bonus.payment',
            'res_id': payment.id,
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_payment_type': 'bonus',
                'default_bonus_batch_ids': [(6, 0, [self.id])],
                'default_bonus_time_range_id': self.bonus_time_range_id.id if self.bonus_time_range_id else False,
            }
        }

    def action_view_payments(self):
        """View all payments that include this batch"""
        self.ensure_one()
        
        # Find payments that include this batch
        payments = self.env['bonus.payment'].search([
            ('bonus_batch_ids', 'in', self.id)
        ])
        
        if not payments:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('No Payments'),
                    'message': _('No payments have been created from this batch yet.'),
                    'type': 'info',
                }
            }
        
        if len(payments) == 1:
            # Open single payment directly
            return {
                'name': _('Bonus Payment - %s') % self.name,
                'type': 'ir.actions.act_window',
                'res_model': 'bonus.payment',
                'res_id': payments[0].id,
                'view_mode': 'form',
                'target': 'current',
            }
        else:
            # Open list view for multiple payments
            return {
                'name': _('Bonus Payments - %s') % self.name,
                'type': 'ir.actions.act_window',
                'res_model': 'bonus.payment',
                'domain': [('id', 'in', payments.ids)],
                'view_mode': 'list,form',
                'target': 'current',
                'context': {
                    'search_default_group_by_state': 1,
                }
            }

    def action_create_payment_from_batches(self):
        """Create payment from selected posted batches (multi-select action)"""
        # This method will be called on multiple selected records
        posted_batches = self.filtered(lambda b: b.state == 'posted')
        
        if not posted_batches:
            raise UserError(_("Only posted batches can be included in payments. Please select posted batches."))
        
        # Check if any of the selected batches already have draft or confirmed payments
        batches_with_existing_payments = []
        existing_payments_info = []

        for batch in posted_batches:
            existing_draft_payments = self.env['bonus.payment'].search([
                ('bonus_batch_ids', 'in', batch.id),
                ('state', 'in', ['draft', 'confirmed']),
            ])

            if existing_draft_payments:
                batches_with_existing_payments.append(batch.name)
                for payment in existing_draft_payments:
                    existing_payments_info.append(f"  • Batch '{batch.name}' → Payment '{payment.name}' ({payment.state})")

        # If any batch has existing draft/confirmed payments, show warning and stop
        if batches_with_existing_payments:
            if len(batches_with_existing_payments) == 1:
                message = _(
                    "Cannot create payment: The following batch is already included in existing draft/confirmed payment(s):\n\n"
                    "%s\n\n"
                    "Please complete or cancel existing payments before creating new ones."
                ) % '\n'.join(existing_payments_info)
            else:
                message = _(
                    "Cannot create payment: %d of the selected batches are already included in existing draft/confirmed payments:\n\n"
                    "%s\n\n"
                    "Please complete or cancel existing payments before creating new ones."
                ) % (len(batches_with_existing_payments), '\n'.join(existing_payments_info))

            raise UserError(message)

        # Check if any batch lines exist with paying amount > 0
        total_batch_lines = 0
        time_ranges = set()
        time_range_ids = set()

        for batch in posted_batches:
            batch_lines_with_amount = batch.batch_line_ids.filtered(lambda l: l.paying_amount > 0)
            total_batch_lines += len(batch_lines_with_amount)
            if batch.bonus_time_range_id:
                time_ranges.add(batch.bonus_time_range_id.display_name)
                time_range_ids.add(batch.bonus_time_range_id.id)

        if total_batch_lines == 0:
            raise UserError(_("No batch lines with paying amount found in the selected batches."))
        
        # Determine which bonus_time_range_id to use
        # If all batches are from the same period, use that period
        bonus_time_range_id = False
        if len(time_range_ids) == 1:
            bonus_time_range_id = list(time_range_ids)[0]

        # Create payment description
        if len(time_ranges) == 1:
            description = f'Payment for {len(posted_batches)} batches from time range: {list(time_ranges)[0]}'
        else:
            description = f'Payment for {len(posted_batches)} batches from {len(time_ranges)} different time ranges'
        
        # Create payment with selected batches
        payment_vals = {
            'name': self.env['ir.sequence'].next_by_code('bonus.payment') or 'New',
            'payment_date': fields.Date.context_today(self),
            'payment_type': 'bonus',
            'bonus_batch_ids': [(6, 0, posted_batches.ids)],
            'bonus_time_range_id': bonus_time_range_id,
            'description': description,
            'company_id': self.env.company.id,
        }
        
        payment = self.env['bonus.payment'].create(payment_vals)
        
        # Post message in chatter for all batches
        for batch in posted_batches:
            batch.message_post(
                body=f'Included in payment {payment.name} along with {len(posted_batches)} batches.',
                message_type='notification'
            )
        
        # Return action to open the created payment
        return {
            'name': _('Created Payment'),
            'type': 'ir.actions.act_window',
            'res_model': 'bonus.payment',
            'res_id': payment.id,
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'form_view_initial_mode': 'edit',
            }
        }

    # def action_create_payment_by_time_range(self):
    #     """Create payment for all posted batches with the same bonus_time_range_id (for single selection)"""
    #     self.ensure_one()
    #
    #     if not self.bonus_time_range_id:
    #         raise UserError(_("No bonus time range selected for this batch."))
    #
    #     if self.state != 'posted':
    #         raise UserError(_("Only posted batches can be included in payments."))
    #
    #     # Find all posted batches with the same bonus_time_range_id
    #     same_time_range_batches = self.search([
    #         ('bonus_time_range_id', '=', self.bonus_time_range_id.id),
    #         ('state', '=', 'posted'),
    #     ])
    #
    #     if not same_time_range_batches:
    #         raise UserError(_("No posted batches found for time range '%s'.") % self.bonus_time_range_id.display_name)
    #
    #     # Use the multi-select action
    #     return same_time_range_batches.action_create_payment_from_batches()
