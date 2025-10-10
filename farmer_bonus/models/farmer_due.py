# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from datetime import datetime


class FarmerDue(models.Model):
    _name = 'farmer.due'
    _description = 'Farmer Due'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'due_date desc, farmer_id'

    name = fields.Char(string='Reference', required=True, default='New', readonly=True, copy=False)

    # Farmer Information
    farmer_id = fields.Many2one('res.partner', string='Farmer', required=True,
                                domain=[('is_farmer', '=', True), ('active_status', '=', 'active')],
                                tracking=True)
    farmer_code = fields.Char(string='Farmer Code', related='farmer_id.producer_code', store=True, readonly=True)

    # Location Information
    chilling_center_id = fields.Many2one('res.company', string='Chilling Center', required=True,
                                        default=lambda self: self.env.company, tracking=True)
    farmer_address = fields.Text(
        string="Address")

    @api.onchange('farmer_id')
    def _onchange_farmer_id(self):
        if self.farmer_id:
            self.farmer_address = self.farmer_id.contact_address

    # Due Information
    due_date = fields.Date(string='Due Date', required=True, default=fields.Date.context_today, tracking=True)
    due_amount = fields.Float(string='Due Amount', required=True, tracking=True,
                              help="Amount that the farmer owes")
    paid_amount = fields.Float(string='Paid Amount', default=0.0, tracking=True)
    remaining_amount = fields.Float(string='Remaining Amount', compute='_compute_remaining_amount', store=True)

    @api.depends('due_amount', 'paid_amount')
    def _compute_remaining_amount(self):
        for record in self:
            record.remaining_amount = record.due_amount - record.paid_amount
            # Only auto-update to 'paid' if the due is in confirmed state and fully paid
            if (record.remaining_amount <= 0 and 
                record.state == 'confirmed' and 
                record.paid_amount >= record.due_amount):
                record.state = 'paid'


    # Additional Information
    description = fields.Text(string='Description', help="Reason for the due amount")
    reference = fields.Char(string='Reference Document', help="Reference to related document/transaction")

    # Status and Management
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('paid', 'Paid'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True)

    payment_date = fields.Date(string='Payment Date', tracking=True)
    payment_reference = fields.Char(string='Payment Reference')

    # Company and Active
    company_id = fields.Many2one('res.company', string='Company',
                                default=lambda self: self.env.company, required=True)
    active = fields.Boolean(string='Active', default=True)

    # Computed fields for display
    farmer_mobile = fields.Char(string='Farmer Mobile', related='farmer_id.mobile', readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                # Generate sequence using the defined sequence
                sequence = self.env['ir.sequence'].next_by_code('farmer.due') or 'New'
                vals['name'] = sequence

        return super(FarmerDue, self).create(vals_list)

    def action_confirm(self):
        """Confirm the farmer due"""
        for record in self:
            # Validate due amount before confirming
            if record.due_amount is None or record.due_amount <= 0:
                raise ValidationError(_("Invalid due amount. Please enter a  due amount before confirming."))
            record.write({'state': 'confirmed'})
            record.message_post(body="Farmer due confirmed.")

    def action_mark_paid(self):
        """Mark the farmer due as paid"""
        for record in self:
            record.write({
                'state': 'paid',
                'payment_date': fields.Date.today()
            })
            record.message_post(body="Farmer due marked as paid.")

    def action_cancel(self):
        """Cancel the farmer due"""
        for record in self:
            record.write({'state': 'cancelled'})
            record.message_post(body="Farmer due cancelled.")

    def action_draft(self):
        """Reset the farmer due to draft"""
        for record in self:
            record.write({'state': 'draft'})
            record.message_post(body="Farmer due reset to draft.")

    @api.constrains('due_amount')
    def _check_due_amount(self):
        """Validate due amount"""
        for record in self:
            if record.due_amount < 0:
                raise ValidationError(_("Due amount cannot be negative."))

    @api.onchange('farmer_id')
    def _onchange_farmer_id(self):
        """Update related fields when farmer changes"""
        if self.farmer_id:
            # Set chilling center if farmer has a specific one
            if hasattr(self.farmer_id, 'chilling_center_id') and self.farmer_id.chilling_center_id:
                self.chilling_center_id = self.farmer_id.chilling_center_id

    def name_get(self):
        """Custom name display"""
        result = []
        for record in self:
            name = f"{record.name} - {record.farmer_id.name} ({record.due_amount:.2f})"
            result.append((record.id, name))
        return result

    @api.depends('farmer_id', 'due_amount', 'due_date')
    def _compute_display_name(self):
        """Compute display name"""
        for record in self:
            if record.farmer_id:
                record.display_name = f"{record.name} - {record.farmer_id.name} ({record.due_amount:.2f})"
            else:
                record.display_name = record.name or 'Farmer Due'
