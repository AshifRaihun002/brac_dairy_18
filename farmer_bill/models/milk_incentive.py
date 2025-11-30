from odoo import api, fields, models, _
from odoo.exceptions import UserError


class MilkIncentive(models.Model):
    _name = 'milk.incentive'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Milk Incentive'

    name = fields.Char(string="Name", required=True, readonly=True, default='New', copy=False)
    company_id = fields.Many2one('res.company', string="Chilling Center", required=True, readonly=True,
                                 default=lambda self: self.env.company)
    date = fields.Date(string="Date", default=fields.Date.context_today, tracking=True)
    remarks = fields.Text(string='Description', tracking=True)
    total_amount = fields.Float(string="Total Amount", compute='_compute_total_amount', store=True)
    line_ids = fields.One2many('milk.incentive.line', 'incentive_id', string="Incentive Lines")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('cancel', 'Cancelled')
    ], tracking=True, copy=False, default='draft')
    journal_id = fields.Many2one('account.journal', string="Journal", check_company=True, tracking=True)
    account_move_ids = fields.One2many('account.move', 'milk_incentive_id', string="Journal Entries")
    account_move_count = fields.Integer(string="Journal Entry Count", compute="_compute_account_move_count", store=True)

    @api.depends('account_move_ids')
    def _compute_account_move_count(self):
        for incentive in self:
            incentive.account_move_count = len(incentive.account_move_ids) if incentive.account_move_ids else 0

    def action_view_account_move(self):
        self.ensure_one()
        return {
            'name': 'Journal Entries',
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'type': 'ir.actions.act_window',
            'domain': [('milk_incentive_id', '=', self.id)],
            'context': {'create': False, 'delete': False},
        }

    def button_cancel(self):
        for incentive in self:
            incentive.state = 'cancel'

    def unlink(self):
        for incentive in self:
            if incentive.state != 'draft':
                raise UserError(_("You can only delete draft records!"))

        return super(MilkIncentive, self).unlink()

    @api.depends('line_ids.amount')
    def _compute_total_amount(self):
        for incentive in self:
            incentive.total_amount = sum(line.amount for line in incentive.line_ids) if incentive.line_ids else 0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals["name"] = self.env["ir.sequence"].next_by_code("milk.incentive") or _("New")

        return super().create(vals_list)

    def button_confirm(self):
        for incentive in self:
            milk_product = self.env['product.product'].sudo().search([('is_milk', '=', True)], limit=1)
            if not milk_product:
                raise UserError("Milk product not found!")

            if not incentive.line_ids:
                raise UserError(_("Please add at least one farmer!"))

            if not incentive.journal_id:
                raise UserError(_("Please select a journal!"))

            move_vals = {
                'ref': incentive.name,
                'date': incentive.date,
                'journal_id': incentive.journal_id.id,
                'milk_incentive_id': incentive.id,
                'company_id': incentive.company_id.id,
                'line_ids': []
            }

            lines = []

            lines.append((0, 0, {
                'name': 'Milk Incentive Expense',
                'account_id': milk_product.property_account_expense_id.id or milk_product.categ_id.property_account_expense_categ_id.id,
                'debit': incentive.total_amount,
                'credit': 0,
                'company_id': incentive.company_id.id,
            }))

            for line in incentive.line_ids:
                if not line.partner_id.property_account_payable_id:
                    raise UserError(f"Partner {line.partner_id.name} has no payable account!")

                payable_acc = line.partner_id.property_account_payable_id

                lines.append((0, 0, {
                    'name': f'Incentive Payable - {line.partner_id.name}',
                    'account_id': payable_acc.id,
                    'credit': line.amount,
                    'debit': 0,
                    'partner_id': line.partner_id.id,
                    'company_id': incentive.company_id.id,
                }))

            move_vals['line_ids'] = lines

            move = self.env['account.move'].sudo().create(move_vals)
            move.sudo().action_post()

            incentive.state = 'confirm'



class MilkIncentiveLine(models.Model):
    _name = 'milk.incentive.line'
    _description = 'Milk Incentive Line'

    incentive_id = fields.Many2one('milk.incentive', string="Incentive", ondelete='cascade')
    company_id = fields.Many2one('res.company', string="Chilling Center", related='incentive_id.company_id', store=True)
    partner_id = fields.Many2one('res.partner', string="Farmer", required=True)
    producer_code = fields.Char(string="Producer Code", related='partner_id.chilling_center_producer_code', store=True)
    amount = fields.Float(string="Amount", required=True)
    state = fields.Selection(related='incentive_id.state', store=True, string='Status')

    _sql_constraints = [
        ('unique_incentive_partner',
         'unique(incentive_id, partner_id)',
         'This farmer is already added to this incentive!'),
    ]

    @api.constrains('amount')
    def _check_amount(self):
        for line in self:
            if line.amount <= 0:
                raise UserError("Amount must be greater than zero!")



class AccountMove(models.Model):
    _inherit = 'account.move'

    milk_incentive_id = fields.Many2one('milk.incentive', string="Milk Incentive")
