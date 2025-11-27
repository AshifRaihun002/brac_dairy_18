# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class CashRequisition(models.Model):
    _name = 'cash.requisition'
    _description = 'Cash Requisition'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(string='Requisition No', required=True, default='New', readonly=True, tracking=True)
    
    # Basic Information
    chilling_center_id = fields.Many2one(
        'res.company',
        string='Chilling Center',
        required=True,
        default=lambda self: self.env.company,
        tracking=True
    )
    amount = fields.Monetary(
        string='Requisition Amount',
        required=True,
        tracking=True,
        currency_field='currency_id'
    )
    purpose = fields.Text(
        string='Purpose',
        required=True,
        tracking=True
    )
    requisition_date = fields.Date(
        string='Requisition Date',
        required=True,
        default=fields.Date.context_today,
        tracking=True
    )
    
    # State Management
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        # ('submitted', 'Submitted for Approval'),
        ('approved', 'Approved'),
        ('merged', 'Merged to Master Requisition'),
        ('received', 'Received'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True, required=True)
    
    # Approval Management
    is_approved = fields.Boolean(string="Is Approved", default=False, tracking=True)
    approval_stage_id = fields.Many2one(
        'approval.line',
        string="Approval Stage",
        compute="_compute_approval_stage",
        store=True,
        readonly=True,
        tracking=True,
        help="Current approval stage."
    )
    approval_history_ids = fields.One2many(
        'approval.history',
        'cash_requisition_id',
        string="Approval History",
        readonly=True
    )
    
    # Bulk Requisition Link
    bulk_requisition_id = fields.Many2one(
        'bulk.cash.requisition',
        string='Master Cash Requisition',
        readonly=True,
        ondelete='set null',
        tracking=True
    )

    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        related='chilling_center_id.currency_id',
        readonly=True
    )

    # Active flag
    active = fields.Boolean(string='Active', default=True)

    journal_id = fields.Many2one(
        'account.journal',
        string='Receiving Journal',
        domain="[('type', '=', ('bank','cash')), ('company_id', '=', chilling_center_id)]"
    )
    receiving_date = fields.Date(string='Receiving Date', default=fields.Date.context_today)
    receiving_amount = fields.Monetary(string='Receiving Amount', currency_field='currency_id')

    account_move_ids = fields.One2many('account.move', 'cash_requisition_id', 'Journal Entries', copy=False)
    journal_entry_count = fields.Integer(compute='_compute_journal_entry_count', string='Journal Entries', store=True)

    sending_date = fields.Date(string='Sending Date', tracking=True)
    sending_journal_id = fields.Many2one(
        'account.journal',
        string='Sending Journal'
    )
    sending_cc_id = fields.Many2one(
        'res.company',
        string='Sending Chilling Center'
    )

    def action_send_mail(self):
        self.ensure_one()
        mail_template = self.env.ref('cash_requisition.cash_requisition_mail_template')
        mail_template.sudo().send_mail(self.id, force_send=True)


    @api.depends('account_move_ids')
    def _compute_journal_entry_count(self):
        for record in self:
            record.journal_entry_count = len(record.account_move_ids) if record.account_move_ids else 0

    def action_view_journal_entries(self):
        self.ensure_one()
        return {
            'name': _('Journal Entries'),
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'type': 'ir.actions.act_window',
            'domain': [('id', 'in', self.account_move_ids.ids)],
            'context': {'create': False, 'delete': False},
        }

    def button_receive(self):
        self.ensure_one()

        ho = self.env['res.company'].sudo().search([('is_head_office', '=', True)])
        if not ho:
            raise UserError(_("Head Office not found!"))

        ho_current_account = ho.current_account_id
        if not ho_current_account:
            raise UserError(_("Head Office Current Account not found!"))

        ho_journal = ho.cash_requisition_journal_id
        if not ho_journal:
            raise UserError(_("Head Office Cash Requisition Journal not found!"))

        if not self.journal_id or not self.receiving_date:
            raise UserError(_("Please select a journal and a date to Receive!"))


        cc_move = self.env['account.move'].sudo().create({
            'journal_id': self.journal_id.id,
            'date': self.receiving_date,
            'ref': f'Receiving for Cash Requisition - {self.name}',
            'company_id': self.chilling_center_id.id,
            'cash_requisition_id': self.id,
            'line_ids': [
                (0, 0, {
                    'account_id': self.journal_id.default_account_id.id,
                    'debit': self.amount,
                    'credit': 0,
                    'company_id': self.chilling_center_id.id,
                    'cash_requisition_id': self.id
                }),
                (0, 0, {
                    'account_id': ho_current_account.id,
                    'credit': self.amount,
                    'debit': 0,
                    'company_id': self.chilling_center_id.id,
                    'cash_requisition_id': self.id
                })
            ]
        })

        cc_move.action_post()

        ho_move = self.env['account.move'].sudo().create({
            'journal_id': ho_journal.id,
            'date': self.receiving_date,
            'ref': f'Head Office Journal Entry for Cash Requisition - {self.name}',
            'company_id': ho.id,
            'cash_requisition_id': self.id,
            'line_ids': [
                (0, 0, {
                    'account_id': self.chilling_center_id.current_account_id.id,
                    'debit': self.amount,
                    'credit': 0,
                    'company_id': ho.id,
                    'cash_requisition_id': self.id
                }),
                (0, 0, {
                    'account_id': self.bulk_requisition_id.chilling_center_id.current_account_id.id or self.sending_cc_id.current_account_id.id,
                    'credit': self.amount,
                    'debit': 0,
                    'company_id': ho.id,
                    'cash_requisition_id': self.id
                })
            ]
        })

        ho_move.action_post()

        self.sudo().write({'state': 'received'})

    @api.depends('name', 'chilling_center_id')
    def _compute_approval_stage(self):
        """Compute the initial approval stage"""
        for rec in self:
            approval = self.env['approval.line'].search(
                [
                    ('approval_type', '=', 'cash_requisition'),
                ],
                order="sequence asc",
                limit=1,
            )
            rec.approval_stage_id = approval

    @api.model_create_multi
    def create(self, vals_list):
        """Generate sequence on create"""
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                sequence = self.env['ir.sequence'].next_by_code('cash.requisition') or 'New'
                vals['name'] = sequence
        return super(CashRequisition, self).create(vals_list)

    @api.constrains('amount')
    def _check_amount(self):
        """Validate that amount is positive"""
        for record in self:
            if record.amount <= 0:
                raise ValidationError(_("Requisition amount must be greater than zero."))

    def action_confirm(self):
        """Confirm the cash requisition"""
        for record in self:
            if record.state != 'draft':
                raise UserError(_("Only draft requisitions can be confirmed."))
            record.write({'state': 'confirmed'})
            record._log_approval_history(
                action_type='confirmed',
                note="Cash requisition confirmed."
            )
            record.message_post(body="Cash requisition confirmed.")

    def action_approve(self):
        """Approve the cash requisition through approval workflow"""
        for rec in self:
            if rec.state != 'confirmed':
                raise UserError(_("Only confirmed requisitions can be approved."))

            rec.ensure_one()
            current_stage = rec.approval_stage_id
            if not current_stage:
                raise UserError(_("No approval stage configured."))

            if rec.env.user not in current_stage.user_ids:
                raise UserError(_("You are not allowed to approve this stage."))

            next_stage = rec.env['approval.line'].search([
                ('approval_type', '=', 'cash_requisition'),
                ('sequence', '>', current_stage.sequence)
            ], order='sequence', limit=1)

            if next_stage:
                # Move to next stage
                rec._log_approval_history(
                    action_type='authorized',
                    stage_id=current_stage.id,
                    to_stage_id=next_stage.id,
                    note=f"Moved from {current_stage.name} to {next_stage.name}"
                )
                rec.write({
                    'approval_stage_id': next_stage.id,
                })
            else:
                # Final approval - complete the process
                rec._log_approval_history(
                    action_type='authorized',
                    stage_id=current_stage.id,
                    note=f"Final approval completed from {current_stage.name}"
                )
                rec.write({
                    'is_approved': True,
                    'state': 'approved'
                })
                rec.message_post(body="Cash requisition approved.")

    def action_cancel(self):
        """Cancel the cash requisition"""
        for record in self:
            if record.state == 'merged':
                raise UserError(_("Cannot cancel requisitions that have been merged to master requisitions."))

            record.write({'state': 'cancelled'})
            record.message_post(body="Cash requisition cancelled.")

    def action_reset_to_draft(self):
        """Reset the cash requisition to draft"""
        for record in self:
            if record.state == 'merged':
                raise UserError(_("Cannot reset requisitions that have been merged to master requisitions."))
            record.write({
                'state': 'draft',
                'is_approved': False
            })
            record._compute_approval_stage()
            record._log_approval_history(
                action_type='draft',
                note="Cash requisition reset to draft."
            )
            record.message_post(body="Cash requisition reset to draft.")

    def _log_approval_history(self, action_type, stage_id=None, to_stage_id=None, note=''):
        """Log approval history"""
        history_vals = {
            'res_model': 'cash.requisition',
            'res_id': self.id,
            'cash_requisition_id': self.id,
            'stage_id': stage_id if stage_id else self.approval_stage_id.id if self.approval_stage_id else False,
            'to_stage_id': to_stage_id if to_stage_id else self.approval_stage_id.id if self.approval_stage_id else False,
            'user_id': self.env.user.id,
            'action_type': action_type,
            'note': note,
        }
        self.env['approval.history'].create(history_vals)

    def action_create_bulk_requisition_from_list(self):
        selected_ids = self.env.context.get('active_ids', [])
        if not selected_ids:
            raise UserError(_("Please select at least one approved requisition."))
        
        selected_requisitions = self.browse(selected_ids)

        if any(req.bulk_requisition_id for req in selected_requisitions):
            raise UserError(_("Cannot merge requisitions that have already been merged to any Master requisition!"))

        non_approved = selected_requisitions.filtered(lambda r: r.state != 'approved')
        if non_approved:
            raise UserError(_("Only approved requisitions can be merged to master requisitions. Please check the selected records."))

        total_amount = sum(selected_requisitions.mapped('amount'))
        
        bulk_vals = {
            'chilling_center_id': self.env.company.id,
            'requisition_amount': total_amount,
            'final_amount': total_amount,
            'requisition_ids': [(6, 0, selected_requisitions.ids)],
        }
        
        bulk_requisition = self.env['bulk.cash.requisition'].create(bulk_vals)

        selected_requisitions.write({
            # 'state': 'merged',
            'bulk_requisition_id': bulk_requisition.id
        })
        
        return {
            'name': _('Master Cash Requisition'),
            'type': 'ir.actions.act_window',
            'res_model': 'bulk.cash.requisition',
            'view_mode': 'form',
            'res_id': bulk_requisition.id,
            'target': 'current',
        }

    def button_send(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Send Money',
            'view_mode': 'form',
            'res_model': 'sending.wizard',
            'view_id': self.env.ref('cash_requisition.view_sending_wizard_form').id,
            'target': 'new',
            'context': {
                'default_cash_requisition_id': self.id,
                'default_amount_to_send': self.amount,
                'default_sending_cc_id': self.env.company.id
            }
        }

