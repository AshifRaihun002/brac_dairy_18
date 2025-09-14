# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    iou_account_id = fields.Many2one('account.account', string='IOU Account')


class AdvanceReason(models.Model):
    """
    This model stores the configurable reasons for an advance.
    Users can add or modify reasons from the UI.
    """
    _name = 'advance.reason'
    _description = 'Reason for Advance'
    _order = 'name'

    name = fields.Char(string='Reason', required=True, translate=True)
    active = fields.Boolean(default=True, help="Set active to false to hide this reason without removing it.")


class IouRequest(models.Model):
    """
    Manages the IOU request and disbursement process.
    """
    _name = 'iou.request'
    _description = 'IOU Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name desc'

    # --- Fields ---
    name = fields.Char(string='IOU Request ID', copy=False,
                       default=lambda self: _("New"))
    iou_type = fields.Selection([
        ('driver', 'Driver'),
        ('employee', 'Employee'),
        ('staff', 'Staff'),
    ], string='IOU For', default='driver', tracking=True)
    employee_id = fields.Many2one('hr.employee', string='Employee',
                                  default=lambda self: self.env['hr.employee'].search(
                                      [('user_id', '=', self.env.user.id)], limit=1), tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', related='employee_id.department_id',
                                    store=True, readonly=True)
    request_date = fields.Date(string='Request Date', default=fields.Date.context_today, tracking=True)
    # trip_ids = fields.Many2many('fleet.trip', string='Related Trips', tracking=True)
    # reason_for_advance = fields.Selection([
    #     ('field_visit', 'Field Visit'),
    #     ('ta_da', 'TA/DA'),
    #     ('other', 'Other'),
    # ], string='Reason for Advance', tracking=True)

    reason_for_advance = fields.Many2one('advance.reason', string='Reason for Advance', tracking=True)

    description = fields.Text(string='Description')
    requested_amount = fields.Float(string='Requested Amount', tracking=True)

    # line_ids = fields.One2many(
    #     # MODIFIED: Renamed relation
    #     'iou.request.line',
    #     'iou_request_id',
    #     string='Expense Lines',
    #     states={'pending_approval': [('readonly', True)], 'approved': [('readonly', True)],
    #             'disbursed': [('readonly', True)], 'settled': [('readonly', True)], 'cancelled': [('readonly', True)]}
    # )
    approved_by_id = fields.Many2one('res.users', string='Approved By', copy=False)
    disbursed_amount = fields.Float(string='Disbursed Amount', copy=False)
    disbursement_date = fields.Date(string='Disbursement Date', copy=False)
    related_journal_entry_id = fields.Many2one('account.move', string='Related Journal Entry',
                                               copy=False)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('pending_approval', 'Pending Approval'),
        ('approved', 'Approved'),
        ('disbursed', 'Disbursed'),
        ('settled', 'Settled'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True)
    iou_account_id = fields.Many2one('account.account', string="IOU Advance Account",
                                     related='employee_id.iou_account_id', tracking=True)
    payment_journal_id = fields.Many2one('account.journal', string='Payment Journal',
                                         domain="[('type', 'in', ('bank', 'cash'))]", tracking=True)

    # @api.depends('line_ids.expense_amount')
    # def _compute_requested_amount(self):
    #     for rec in self:
    #         rec.requested_amount = sum(rec.line_ids.mapped('expense_amount'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                company = self.env['res.company'].sudo().browse(vals.get('company_id')) or self.env.company
                prefix = ''.join(word[0] for word in company.name.split() if word).upper()
                vals['name'] = f"IOU/{prefix}/{self.env['ir.sequence'].next_by_code('iou.request') or 'New'}"
        return super(IouRequest, self).create(vals_list)

    @api.model_create_multi
    def create(self, vals_list):


        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                # Use company_id
                company = self.env['res.company'].sudo().browse(vals.get('company_id')) or self.env.company

                # Generate prefix from company name initials
                prefix = ''.join(word[0] for word in company.name.split() if word).upper()

                # Get sequence
                seq = self.env['ir.sequence'].next_by_code('iou.request') or '00001'

                # Final name format
                vals['name'] = f"IOU-{prefix}-{seq}"

        return super().create(vals_list)

    # def action_submit_for_approval(self):
    #     self.ensure_one()
    #     if not self.line_ids:
    #         raise ValidationError(_('You must add at least one expense line.'))
    #     if self.requested_amount <= 0:
    #         raise ValidationError(_('Total Requested Amount must be greater than zero.'))
    #     self.write({'state': 'pending_approval'})

    def action_approve(self):
        self.write({'state': 'approved', 'approved_by_id': self.env.user.id})

    def action_disburse(self):
        self.ensure_one()
        if not self.iou_account_id or not self.payment_journal_id:
            raise UserError(_('Please select the IOU Advance Account and Payment Journal.'))
        journal_entry = self._create_journal_entry()
        self.write({
            'state': 'disbursed',
            'disbursed_amount': self.requested_amount,
            'disbursement_date': fields.Date.context_today(self),
            'related_journal_entry_id': journal_entry.id,
        })

    def _create_journal_entry(self):
        self.ensure_one()
        move_vals = {
            'ref': self.name,
            'journal_id': self.payment_journal_id.id,
            'date': fields.Date.context_today(self),
            'line_ids': [
                (0, 0, {'name': f'IOU Advance for {self.employee_id.name}', 'account_id': self.iou_account_id.id,
                        'debit': self.requested_amount, 'credit': 0.0}),
                (0, 0, {'name': f'IOU Advance for {self.employee_id.name}',
                        'account_id': self.payment_journal_id.default_account_id.id, 'debit': 0.0,
                        'credit': self.requested_amount}),
            ],
        }
        move = self.env['account.move'].sudo().create(move_vals)
        move.action_post()
        return move

    def action_settle(self):
        self.write({'state': 'settled'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def action_reset_to_draft(self):
        self.write({'state': 'draft'})

#
# class IouRequestLine(models.Model):
#     _name = 'iou.request.line'
#     _description = 'IOU Request Line'
#
#     iou_request_id = fields.Many2one(
#         # MODIFIED: Renamed relation
#         'iou.request',
#         string='IOU Request',
#         ondelete='cascade'
#     )
#     name = fields.Char(string='Purpose', )
#     expense_date = fields.Date(string='Expense Date', default=fields.Date.context_today)
#     expense_amount = fields.Float(string='Amount', )
#     account_id = fields.Many2one('account.account', string='Expense Account', required=False)
