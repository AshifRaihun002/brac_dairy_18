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
