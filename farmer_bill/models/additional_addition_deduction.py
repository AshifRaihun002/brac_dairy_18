from odoo import models, fields, api, _
from odoo.exceptions import UserError


class AdditionalAdditionDeduction(models.Model):
    _name = 'additional.addition.deduction'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Additional Addition Deduction'

    name = fields.Char(string='Name', required=True, readonly=True, default='New', copy=False)
    type = fields.Selection([('addition', 'Addition'), ('deduction', 'Deduction')], string='Type', required=True,
                            tracking=True)
    amount = fields.Float(string='Amount', required=True, tracking=True)
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today, tracking=True)
    farmer_bill_line_id = fields.Many2one('farmer.bill.line',string="Farmer Bill Line", tracking=True)
    farmer_bill_id = fields.Many2one('farmer.bill', string='Farmer Bill')
    is_adjusted = fields.Boolean(string='Is Adjusted', default=False)
    addition_type = fields.Selection([('ai_bill_incentive', 'AI Bill Incentive'), ('other_addition', 'Other Addition')],
                                     string='Addition Type', tracking=True)
    deduction_type = fields.Selection([('other_deduction', 'Other Deduction')], string='Deduction Type', tracking=True)
    state = fields.Selection([('draft', 'Draft'), ('confirmed', 'Confirmed')], string='Status', default='draft',
                             tracking=True)
    chilling_center_id = fields.Many2one('res.company', string='Chilling Center', tracking=True,
                                         default=lambda self: self.env.company, required=True)
    cc_code = fields.Char(string='Chilling Center Code', related='chilling_center_id.cc_code', store=True)
    producer_id = fields.Many2one('res.partner', string='Producer', tracking=True)
    producer_code = fields.Char(string='Producer Code', related='producer_id.producer_code', store=True)
    adjustment_move_id = fields.Many2one('account.move', string="Adjustment Journal Entry")
    addition_deduction_move_ids = fields.One2many('account.move', 'additional_addition_deduction_id',
                                                  string="Additional Addition Deduction Journal Entries")
    ai_move_count = fields.Integer(string="AI Move Count", compute="_compute_ai_bill_count", store=True)

    @api.depends('addition_deduction_move_ids.is_ai_bill_incentive')
    def _compute_ai_bill_count(self):
        for record in self:
            record.ai_move_count = len(record.addition_deduction_move_ids.sudo().filtered(
                lambda move: move.is_ai_bill_incentive)) if record.addition_deduction_move_ids else 0

    def action_view_ai_bill_incentives(self):
        self.ensure_one()
        return {
            'name': 'AI Bill Incentive',
            'type': 'ir.actions.act_window',
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'domain': [('is_ai_bill_incentive', '=', True), ('id', 'in', self.addition_deduction_move_ids.ids)],
            'context': {'create': False, 'delete': False},
            'target': 'current',
        }

    def button_confirm(self):
        for record in self:
            if record.state == 'draft':
                if record.type == 'addition' and record.addition_type == 'ai_bill_incentive':
                    record.sudo().action_post_incentive_journal_entry()

                record.state = 'confirmed'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                chilling_center_id = vals.get("chilling_center_id") or self.env.company.id
                company = self.env["res.company"].browse(chilling_center_id)

                prefix = ''.join(word[0].upper() for word in company.name.split() if word)

                type_prefix = "ADD" if vals.get("type") == "addition" else "DED"

                seq = self.env['ir.sequence'].next_by_code('additional.addition.deduction') or '000000'

                vals["name"] = f"{prefix}-{type_prefix}-{seq}"

        return super().create(vals_list)

    def unlink(self):
        for record in self:
            if record.state != 'draft':
                raise UserError(_("You can only delete draft records!"))

        return super().unlink()

    def action_adjust(self):
        self.ensure_one()
        if not self.chilling_center_id.deduction_account_id or not self.chilling_center_id.addition_account_id or not self.chilling_center_id.addition_deduction_journal_id:
            raise UserError(_("Please configure addition and deduction journal and accounts for the chilling center!"))

        if self.state == 'confirmed' and not self.adjustment_move_id:
            move = self.env['account.move'].sudo().create({
                'date': self.date,
                'journal_id': self.chilling_center_id.addition_deduction_journal_id.id,
                'ref': f"Additional Addition Deduction for {self.farmer_bill_id.name} - {self.name}",
                'company_id': self.chilling_center_id.id,
                'farmer_bill_line_adjustment_id': self.farmer_bill_line_id.id,
                'farmer_bill_id': self.farmer_bill_id.id,
                'additional_addition_deduction_id': self.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': self.producer_id.property_account_payable_id.id if self.type == 'deduction' else self.chilling_center_id.addition_account_id.id,
                        'partner_id': self.producer_id.id,
                        'debit': self.amount,
                        'credit': 0,
                        'company_id': self.chilling_center_id.id,
                        'name':f"Additional Addition Deduction for {self.farmer_bill_id.name} - {self.name}",
                    }),
                    (0, 0, {
                        'account_id': self.producer_id.property_account_payable_id.id if self.type == 'addition' else self.chilling_center_id.deduction_account_id.id,
                        'debit': 0,
                        'partner_id': self.producer_id.id,
                        'credit': self.amount,
                        'company_id': self.chilling_center_id.id,
                        'name': f"Additional Addition Deduction for {self.farmer_bill_id.name} - {self.name}",
                    }),
                ]
            })
            move.sudo().action_post()

    def action_post_incentive_journal_entry(self):
        self.ensure_one()

        ai_bill_incentive_account = int(self.env['ir.config_parameter'].sudo().get_param('farmer_bill.ai_bill_incentive_account_id'))
        incentive_account = self.env['account.account'].sudo().browse(ai_bill_incentive_account)
        if not incentive_account:
            raise UserError(_("Please configure AI Bill Incentive Account!"))

        ho = self.env['res.company'].search([('is_head_office', '=', True)])
        ho_current_account = ho.current_account_id
        ho_addition_journal = ho.addition_deduction_journal_id
        if not ho or not ho_current_account or not ho_addition_journal:
            raise UserError("Head Office Current Account or Addition Journal not found!")

        cc_move = self.env['account.move'].sudo().create({
            'date': self.date,
            'journal_id': self.chilling_center_id.addition_deduction_journal_id.id,
            'ref': f"AI Bill incentive for {self.producer_id.name} - {self.name}",
            'company_id': self.chilling_center_id.id,
            'additional_addition_deduction_id': self.id,
            'is_ai_bill_incentive': True,
            'line_ids': [
                (0, 0, {
                    'account_id': ho_current_account.id,
                    'partner_id': self.producer_id.id,
                    'debit': self.amount,
                    'credit': 0,
                    'company_id': self.chilling_center_id.id,
                    'name': f"AI Bill incentive for {self.producer_id.name}",
                }),
                (0, 0, {
                    'account_id': self.producer_id.property_account_payable_id.id,
                    'debit': 0,
                    'partner_id': self.producer_id.id,
                    'credit': self.amount,
                    'company_id': self.chilling_center_id.id,
                    'name': f"AI Bill incentive for {self.producer_id.name}",
                }),
            ]
        })
        cc_move.sudo().action_post()

        ho_move = self.env['account.move'].sudo().create({
            'date': self.date,
            'journal_id': ho_addition_journal.id,
            'ref': f"AI Bill incentive for {self.producer_id.name} - {self.name}",
            'company_id': ho.id,
            'additional_addition_deduction_id': self.id,
            'is_ai_bill_incentive': True,
            'line_ids': [
                (0, 0, {
                    'account_id': incentive_account.id,
                    'partner_id': self.producer_id.id,
                    'debit': self.amount,
                    'credit': 0,
                    'company_id': ho.id,
                    'name': f"AI Bill incentive for {self.producer_id.name}",
                }),
                (0, 0, {
                    'account_id': self.chilling_center_id.current_account_id.id,
                    'debit': 0,
                    'partner_id': self.producer_id.id,
                    'credit': self.amount,
                    'company_id': ho.id,
                    'name': f"AI Bill incentive for {self.producer_id.name}",
                }),
            ]
        })
        ho_move.sudo().action_post()

        self.is_adjusted = True
