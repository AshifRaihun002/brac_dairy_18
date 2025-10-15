from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    calculate_vds_tds = fields.Boolean(string='Calculate VDS/TDS', default=False, tracking=True)

    vds_tds_calculation = fields.Selection([('including_vat_tax', 'Including VAT and Tax'),
                                            ('excluding_vat_tax', 'Excluding VAT and Tax'),
                                            ('vat_exclude_tax_include', 'VAT Exclude Tax Included'),
                                            ('vat_exempted_tax_include', 'VAT Exempted Tax Included'),
                                            ('vat_include_tax_exempted', 'VAT Included Tax Exempted')],
                                           string='VDS/TDS Selection', default='including_vat_tax', tracking=True)

    vds_tds_calculation_amount = fields.Float(string='VDS/TDS Calculation Amount', tracking=True)

    vds_category_id = fields.Many2one('vds.tds.category', string='VDS Category', tracking=True)
    tds_category_id = fields.Many2one('vds.tds.category', string='TDS Category', tracking=True)

    tax_base_amount = fields.Float(string='Tax Base Amount', compute='_compute_tax_base_amount', store=True,
                                   tracking=True, default=0.0)
    accumulated_tax_base_amount = fields.Float(string='Accumulated Tax Base Amount', compute='_compute_tax_base_amount',
                                               store=True, tracking=True, default=0.0)
    vds_amount = fields.Float(string='VDS Amount', compute='_compute_tax_base_amount', store=True, tracking=True,
                              default=0.0)
    tds_amount = fields.Float(string='TDS Amount', compute='_compute_tax_base_amount', store=True, tracking=True,
                              default=0.0)
    net_payment = fields.Float(string='Net Payment', compute='_compute_tax_base_amount', store=True, tracking=True,
                               default=0.0)
    total_bill_amount = fields.Float(string='Total Bill Amount', compute='_compute_tax_base_amount', store=True,
                                     tracking=True, default=0.0)
    vds_tds_line_ids = fields.One2many('vds.tds.line', 'payment_id', string='VDS/TDS Line')
    total_vds_amount = fields.Float(string='Total VDS Amount', compute='_compute_total_net_payment', store=True,
                                    tracking=True, default=0.0)
    total_tds_amount = fields.Float(string='Total TDS Amount', compute='_compute_total_net_payment', store=True,
                                    tracking=True, default=0.0)
    total_net_payment = fields.Float(string='Total Net Payment', compute='_compute_total_net_payment', store=True,
                                     tracking=True, default=0.0)

    vds_tds_move_ids = fields.One2many('account.move', 'vds_tds_payment_id', string='VDS/TDS Journal Entries')

    @api.depends('vds_tds_line_ids.vds_amount', 'vds_tds_line_ids.tds_amount', 'vds_tds_line_ids.net_payment')
    def _compute_total_net_payment(self):
        for rec in self:
            if rec.vds_tds_line_ids:
                rec.total_vds_amount = sum(rec.vds_tds_line_ids.mapped('vds_amount'))
                rec.total_tds_amount = sum(rec.vds_tds_line_ids.mapped('tds_amount'))
                rec.total_net_payment = sum(rec.vds_tds_line_ids.mapped('net_payment'))
            else:
                rec.total_vds_amount = 0.0
                rec.total_tds_amount = 0.0
                rec.total_net_payment = 0.0

    @api.constrains('vds_tds_calculation_amount')
    def check_vds_tds_calculation_amount(self):
        for rec in self:
             if rec.vds_tds_calculation_amount > rec.amount:
                raise ValidationError("VDS/TDS Calculation Amount cannot be greater than Payment Amount!")

    @api.depends('vds_tds_calculation_amount', 'vds_tds_calculation', 'vds_category_id.percentage', 'tds_category_id.percentage')
    def _compute_tax_base_amount(self):
        for rec in self:
            amount = rec.vds_tds_calculation_amount or 0.0
            vds_perc = rec.vds_category_id.percentage if rec.vds_category_id else 0.0
            tds_perc = rec.tds_category_id.percentage if rec.tds_category_id else 0.0


            base = accum_base = vds_amt = tds_amt = net = total_bill_amount = 0.0

            if rec.vds_tds_calculation == 'including_vat_tax':
                divisor = (100 + vds_perc) if vds_perc else 1
                base = (amount * 100) / divisor if amount else 0.0
                accum_base = base
                vds_amt = accum_base * (vds_perc / 100.0)
                tds_amt = accum_base * (tds_perc / 100.0)
                net = amount - vds_amt - tds_amt
                total_bill_amount = amount

            elif rec.vds_tds_calculation == 'vat_exempted_tax_include':
                base = amount
                accum_base = base
                tds_amt = accum_base * (tds_perc / 100.0)
                vds_amt = 0.0
                net = amount - tds_amt
                total_bill_amount = amount

            elif rec.vds_tds_calculation == 'vat_include_tax_exempted':
                divisor = (100 + vds_perc) if vds_perc else 1
                base = (amount * 100) / divisor if amount else 0.0
                accum_base = base
                vds_amt = accum_base * (vds_perc / 100.0)
                tds_amt = 0.0
                net = amount - vds_amt
                total_bill_amount = amount

            elif rec.vds_tds_calculation == 'vat_exclude_tax_include':
                total_bill_amount = amount
                divisor = (100 + vds_perc) if vds_perc else 1
                base = (amount * 100) / divisor if amount else 0.0
                accum_base = base
                vds_amt = accum_base * (vds_perc / 100.0)
                tds_amt = accum_base * (tds_perc / 100.0)
                net = total_bill_amount - vds_amt - tds_amt

            elif rec.vds_tds_calculation == 'excluding_vat_tax':
                total_bill_amount = amount
                divisor = (100 + vds_perc) if vds_perc else 1
                base = (amount * 100) / divisor if amount else 0.0
                accum_base = base
                vds_amt = accum_base * (vds_perc / 100.0)
                tds_amt = accum_base * (tds_perc / 100.0)
                net = total_bill_amount - vds_amt - tds_amt

            rec.tax_base_amount = round(base, 0)
            rec.accumulated_tax_base_amount = round(accum_base, 0)
            rec.vds_amount = round(vds_amt, 0)
            rec.tds_amount = round(tds_amt, 0)
            rec.net_payment = round(net, 0)
            rec.total_bill_amount = round(total_bill_amount, 0)

    def button_add_vds_tds_line(self):
        for rec in self:
            self.env['vds.tds.line'].sudo().create({
                'payment_id': rec.id,
                'vds_tds_calculation_amount': rec.vds_tds_calculation_amount,
                'vds_category_id': rec.vds_category_id.id,
                'tds_category_id': rec.tds_category_id.id,
                'tax_base_amount': rec.tax_base_amount,
                'accumulated_tax_base_amount': rec.accumulated_tax_base_amount,
                'vds_amount': rec.vds_amount,
                'tds_amount': rec.tds_amount,
                'net_payment': rec.net_payment,
                'total_bill_amount': rec.total_bill_amount,
            })

            rec.vds_tds_calculation_amount = rec.tax_base_amount = rec.accumulated_tax_base_amount = rec.vds_amount = rec.tds_amount = rec.net_payment = rec.total_bill_amount = 0.0
            rec.vds_category_id = False
            rec.tds_category_id = False

    def action_vds_tds_journal_entry(self):
        self.ensure_one()
        if self.calculate_vds_tds and self.vds_tds_line_ids:
            line_vals = []

            debit_amount = self.amount - self.total_net_payment
            if debit_amount <= 0:
                raise ValidationError(_("Nothing to Debit!"))

            line_vals.append((0, 0, {
                'account_id': self.journal_id.default_account_id.id,
                'debit': debit_amount,
                'credit': 0.0,
                'name': _("Net amount adjustment"),
            }))

            vds_by_account = {}
            for line in self.vds_tds_line_ids:
                if line.vds_amount and line.vds_category_id and line.vds_category_id.account_id:
                    acc = line.vds_category_id.account_id.id
                    vds_by_account[acc] = vds_by_account.get(acc, 0.0) + line.vds_amount

            for acc_id, total_vds in vds_by_account.items():
                line_vals.append((0, 0, {
                    'account_id': acc_id,
                    'debit': 0.0,
                    'credit': total_vds,
                    'name': _("VDS amount adjustment"),
                }))

            tds_by_account = {}
            for line in self.vds_tds_line_ids:
                if line.tds_amount and line.tds_category_id and line.tds_category_id.account_id:
                    acc = line.tds_category_id.account_id.id
                    tds_by_account[acc] = tds_by_account.get(acc, 0.0) + line.tds_amount

            for acc_id, total_tds in tds_by_account.items():
                line_vals.append((0, 0, {
                    'account_id': acc_id,
                    'debit': 0.0,
                    'credit': total_tds,
                    'name': _("TDS amount adjustment"),
                }))

            move = self.env['account.move'].sudo().create({
                'journal_id': self.journal_id.id,
                'date': self.date,
                'ref': f"VDS/TDS Journal Entry for Payment {self.name}",
                'vds_tds_payment_id': self.id,
                'line_ids': line_vals,
            })

            move.action_post()

    def action_post(self):
        res = super(AccountPayment, self).action_post()
        for payment in self:
            if payment.calculate_vds_tds and payment.vds_tds_line_ids:
                if payment.vds_tds_move_ids:
                    for move in payment.vds_tds_move_ids:
                        if move.state == 'draft':
                           move.action_post()
                else:
                    payment.action_vds_tds_journal_entry()
        return res

    def action_draft(self):
        res = super(AccountPayment, self).action_draft()
        for payment in self:
            if payment.vds_tds_move_ids:
                for move in payment.vds_tds_move_ids:
                    if move.state == 'posted':
                        move.button_draft()

        return res


class VdsTdsLine(models.Model):
    _name = 'vds.tds.line'
    _description = 'VDS/TDS Line'

    payment_id = fields.Many2one('account.payment', string='Payment', ondelete='cascade')
    vds_tds_calculation_amount = fields.Float(string='VDS/TDS Calculation Amount', tracking=True)

    vds_category_id = fields.Many2one('vds.tds.category', string='VDS Category', tracking=True)
    tds_category_id = fields.Many2one('vds.tds.category', string='TDS Category', tracking=True)

    tax_base_amount = fields.Float(string='Tax Base Amount', default=0.0)
    accumulated_tax_base_amount = fields.Float(string='Accumulated Tax Base Amount', default=0.0)
    vds_amount = fields.Float(string='VDS Amount', default=0.0)
    tds_amount = fields.Float(string='TDS Amount', default=0.0)
    net_payment = fields.Float(string='Net Payment', default=0.0)
    total_bill_amount = fields.Float(string='Total Bill Amount', default=0.0)



class AccountMove(models.Model):
    _inherit = 'account.move'

    vds_tds_payment_id = fields.Many2one('account.payment', string='VDS/TDS Payment Reference')
