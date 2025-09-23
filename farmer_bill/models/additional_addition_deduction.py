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
    farmer_bill_id = fields.Many2one('farmer.bill', string='Farmer Bill', tracking=True)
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

    def button_confirm(self):
        for record in self:
            if record.state == 'draft':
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
