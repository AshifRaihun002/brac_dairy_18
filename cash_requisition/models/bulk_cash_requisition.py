# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class BulkCashRequisition(models.Model):
    _name = 'bulk.cash.requisition'
    _description = 'Bulk Cash Requisition'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(
        string='Bulk Requisition No',
        required=True,
        default='New',
        readonly=True,
        tracking=True
    )
    
    # Basic Information
    chilling_center_id = fields.Many2one(
        'res.company',
        string='Requesting Chilling Center',
        default=lambda self: self.env.company,
        tracking=True
    )
    requisition_date = fields.Date(
        string='Requisition Date',
        required=True,
        default=fields.Date.context_today,
        tracking=True
    )
    
    # Requisition Lines
    requisition_ids = fields.Many2many(
        'cash.requisition',
        'bulk_cash_requisition_rel',
        'bulk_id',
        'requisition_id',
        string='Cash Requisitions',
        domain="[('state', '=', 'approved')]",
        tracking=True
    )
    requisition_count = fields.Integer(
        string='Requisition Count',
        compute='_compute_requisition_count',
        store=True
    )
    
    # Amount Fields
    requisition_amount = fields.Monetary(
        string='Total Requisition Amount',
        compute='_compute_requisition_amount',
        store=True,
        currency_field='currency_id',
        help="Sum of all selected requisition amounts"
    )
    adjustment_amount = fields.Monetary(
        string='Adjustment Amount',
        default=0.0,
        tracking=True,
        currency_field='currency_id',
        help="Additional amount to add (+) or deduct (-)"
    )
    final_amount = fields.Monetary(
        string='Final Amount',
        compute='_compute_final_amount',
        store=True,
        inverse='_inverse_final_amount',
        tracking=True,
        currency_field='currency_id',
        help="Final amount after adjustments"
    )

    received_amount = fields.Monetary(
        string='Received Amount',
        currency_field='currency_id'
    )

    remaining_amount = fields.Monetary(
        string='Remaining Amount',
        compute='_compute_remaining_amount',
        store=True,
        currency_field='currency_id'
    )
    
    # Purpose and Notes
    purpose = fields.Text(
        string='Purpose',
        compute='_compute_purpose',
        store=True,
        readonly=False
    )
    adjustment_note = fields.Text(
        string='Adjustment Note',
        tracking=True
    )

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('approved', 'Approved'),
        ('done', 'Disbursed'),
        ('received', 'Received'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True, required=True)
    
    # Company and Currency
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        related='chilling_center_id',
        store=True,
        readonly=True
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        related='chilling_center_id.currency_id',
        readonly=True
    )
    
    # Active flag
    active = fields.Boolean(string='Active', default=True)
    journal_id = fields.Many2one('account.journal', string='Receiving Journal',
                                 domain="[('type', '=', ('bank','cash')), ('company_id', '=', chilling_center_id)]")
    receiving_date = fields.Date(string='Receiving Date', default=fields.Date.context_today)

    account_move_ids = fields.One2many('account.move', 'bulk_cash_requisition_id', 'Journal Entries', copy=False)
    journal_entry_count = fields.Integer(compute='_compute_journal_entry_count', string='Journal Entries', store=True)

    @api.depends('final_amount', 'received_amount')
    def _compute_remaining_amount(self):
        for record in self:
            if record.final_amount and record.received_amount:
                record.remaining_amount = record.final_amount - record.received_amount
            else:
                record.remaining_amount = 0

    @api.depends('account_move_ids')
    def _compute_journal_entry_count(self):
        for record in self:
            record.journal_entry_count = len(record.account_move_ids) if record.account_move_ids else 0

    def action_view_journal_entries(self):
        return {
            'name': 'Journal Entries',
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'domain': [('bulk_cash_requisition_id', '=', self.id)],
            'type': 'ir.actions.act_window',
            'context': {'create': False, 'delete': False},
        }

    @api.depends('requisition_ids')
    def _compute_requisition_count(self):
        """Compute the count of requisitions"""
        for record in self:
            record.requisition_count = len(record.requisition_ids)

    @api.depends('requisition_ids', 'requisition_ids.amount')
    def _compute_requisition_amount(self):
        """Compute total requisition amount from selected requisitions"""
        for record in self:
            record.requisition_amount = sum(record.requisition_ids.mapped('amount'))

    @api.depends('requisition_amount', 'adjustment_amount')
    def _compute_final_amount(self):
        """Compute final amount after adjustments"""
        for record in self:
            record.final_amount = record.requisition_amount + record.adjustment_amount

    def _inverse_final_amount(self):
        """Allow manual editing of final amount and compute adjustment"""
        for record in self:
            if record.requisition_amount:
                record.adjustment_amount = record.final_amount - record.requisition_amount

    @api.depends('requisition_ids', 'requisition_ids.purpose')
    def _compute_purpose(self):
        """Compute purpose from selected requisitions"""
        for record in self:
            if record.requisition_ids:
                purposes = record.requisition_ids.mapped('purpose')
                unique_purposes = list(set(filter(None, purposes)))
                record.purpose = '\n'.join(unique_purposes) if unique_purposes else ''
            else:
                record.purpose = ''

    @api.model_create_multi
    def create(self, vals_list):
        """Generate sequence on create"""
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                sequence = self.env['ir.sequence'].next_by_code('bulk.cash.requisition') or 'New'
                vals['name'] = sequence
        return super(BulkCashRequisition, self).create(vals_list)

    # @api.constrains('requisition_ids')
    # def _check_requisitions(self):
    #     """Validate requisitions"""
    #     for record in self:
    #         if not record.requisition_ids:
    #             raise ValidationError(_("At least one cash requisition must be selected."))
    #
    #         # Check all requisitions are from the same chilling center
    #         # companies = record.requisition_ids.mapped('chilling_center_id')
    #         # if len(companies) > 1:
    #         #     raise ValidationError(_("All requisitions must be from the same chilling center."))
    #
    #         # Check all requisitions are approved
    #         non_approved = record.requisition_ids.filtered(lambda r: r.state != 'approved')
    #         if non_approved:
    #             raise ValidationError(_("Only approved requisitions can be added to bulk requisition."))

    @api.constrains('final_amount')
    def _check_final_amount(self):
        """Validate final amount"""
        for record in self:
            if record.final_amount <= 0:
                raise ValidationError(_("Final amount must be greater than zero."))

    @api.onchange('requisition_ids')
    def _onchange_requisition_ids(self):
        """Update chilling center when requisitions are selected"""
        if self.requisition_ids and not self.chilling_center_id:
            self.chilling_center_id = self.requisition_ids[0].chilling_center_id

    def action_confirm(self):
        """Confirm the bulk requisition"""
        for record in self:
            if record.state != 'draft':
                raise UserError(_("Only draft bulk requisitions can be confirmed."))
            # if not record.requisition_ids:
            #     raise UserError(_("Please select at least one requisition."))
            #
            # Mark selected requisitions as merged
            if record.requisition_ids:
                record.requisition_ids.write({
                    'state': 'merged',
                    'bulk_requisition_id': record.id
                })
            
            record.write({'state': 'confirmed'})
            record.message_post(body="Bulk cash requisition confirmed.")

    def action_approve(self):
        """Approve the bulk requisition"""
        for record in self:
            if record.state != 'confirmed':
                raise UserError(_("Only confirmed bulk requisitions can be approved."))
            record.write({'state': 'approved'})
            record.message_post(body="Bulk cash requisition approved.")

    def action_done(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Disbursement',
            'res_model': 'disbursement.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_bulk_requisition_id': self.id,
                'default_requesting_cc_id': self.chilling_center_id.id,
                'default_amount_to_disburse': self.final_amount
            },
        }

    def button_receive(self):
        self.ensure_one()

        if not self.journal_id or not self.receiving_date:
            raise UserError(_("Please select a journal and a date to Receive!"))

        ho = self.env['res.company'].sudo().search([('is_head_office', '=', True)])
        if not ho:
            raise UserError(_("Head Office not found!"))

        ho_current_account = ho.current_account_id
        if not ho_current_account:
            raise UserError(_("Head Office Current Account not found!"))

        move = self.env['account.move'].sudo().create({
            'journal_id': self.journal_id.id,
            'date': self.receiving_date,
            'ref': f'Receiving for Master Cash Requisition - {self.name}',
            'company_id': self.chilling_center_id.id,
            'bulk_cash_requisition_id': self.id,
            'line_ids': [
                (0, 0, {
                    'account_id': self.journal_id.default_account_id.id,
                    'debit': self.final_amount,
                    'credit': 0,
                    'name': f'Receiving for Master Cash Requisition - {self.name}',
                    'company_id': self.chilling_center_id.id,
                    'bulk_cash_requisition_id': self.id
                }),
                (0, 0, {
                    'account_id': ho_current_account.id,
                    'credit': self.final_amount,
                    'debit': 0,
                    'name': f'Receiving for Master Cash Requisition - {self.name}',
                    'company_id': self.chilling_center_id.id,
                    'bulk_cash_requisition_id': self.id
                })
            ]
        })

        move.action_post()
        self.sudo().write({'state': 'received'})


    def action_cancel(self):
        """Cancel the bulk requisition"""
        for record in self:
            if record.state == 'done':
                raise UserError(_("Cannot cancel completed bulk requisitions."))
            
            # Reset requisitions back to approved state
            record.requisition_ids.write({
                'state': 'approved',
                'bulk_requisition_id': False
            })
            
            record.write({'state': 'cancelled'})
            record.message_post(body="Bulk cash requisition cancelled.")

    def action_reset_to_draft(self):
        """Reset the bulk requisition to draft"""
        for record in self:
            if record.state == 'done':
                raise UserError(_("Cannot reset completed bulk requisitions to draft."))
            
            # Reset requisitions back to approved state if not in draft
            if record.state != 'draft':
                record.requisition_ids.write({
                    'state': 'approved',
                    'bulk_requisition_id': False
                })
            
            record.write({'state': 'draft'})
            record.message_post(body="Bulk cash requisition reset to draft.")

    def action_view_requisitions(self):
        """View selected requisitions"""
        self.ensure_one()
        
        return {
            'name': _('Cash Requisitions'),
            'type': 'ir.actions.act_window',
            'res_model': 'cash.requisition',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.requisition_ids.ids)],
            'context': {'create': False},
            'target': 'current',
        }

    def action_adjust_amount(self):
        """Open wizard to adjust the final amount"""
        self.ensure_one()
        
        return {
            'name': _('Adjust Amount'),
            'type': 'ir.actions.act_window',
            'res_model': 'bulk.cash.requisition.adjustment.wizard',
            'view_mode': 'form',
            'context': {
                'default_bulk_requisition_id': self.id,
            },
            'target': 'new',
        }

    # def button_send_to_other_cc(self):
    #     self.ensure_one()
    #     requisitions = self.requisition_ids
    #
    #     if not self.sending_date:
    #         raise UserError(_("Please select a date to Send!"))
    #
    #     ho = self.env['res.company'].sudo().search([('is_head_office', '=', True)])
    #     if not ho:
    #         raise UserError(_("Head Office not found!"))
    #
    #     ho_current_account = ho.current_account_id
    #     if not ho_current_account:
    #         raise UserError(_("Head Office Current Account not found!"))
    #
    #     for req in requisitions:
    #         move = self.env['account.move'].sudo().create({
    #             'journal_id': self.journal_id.id,
    #             'date': self.sending_date,
    #             'ref': f'Sending to - {req.chilling_center_id.name} for Master Cash Requisition - {self.name}',
    #             'company_id': self.chilling_center_id.id,
    #             'bulk_cash_requisition_id': self.id,
    #             'line_ids': [
    #                 (0, 0, {
    #                     'account_id': ho_current_account.id,
    #                     'debit': self.final_amount,
    #                     'credit': 0,
    #                     'name': f'Sending to - {req.chilling_center_id.name} for Master Cash Requisition - {self.name}',
    #                     'company_id': self.chilling_center_id.id,
    #                     'bulk_cash_requisition_id': self.id
    #                 }),
    #                 (0, 0, {
    #                     'account_id': self.journal_id.default_account_id.id,
    #                     'credit': self.final_amount,
    #                     'debit': 0,
    #                     'name': f'Sending to - {req.chilling_center_id.name} for Master Cash Requisition - {self.name}',
    #                     'company_id': self.chilling_center_id.id,
    #                     'bulk_cash_requisition_id': self.id
    #                 })
    #             ]
    #         })
    #
    #         move.action_post()
    #         req.receiving_move_id = move.id

