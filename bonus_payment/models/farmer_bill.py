from odoo import models, fields, api, _
from odoo.exceptions import UserError


class FarmerBill(models.Model):
    _inherit = 'farmer.bill'

    payment_id = fields.Many2one('bonus.payment', string='Payment', copy=False)

    def action_view_farmer_payment(self):
        self.ensure_one()
        return {
            'name': _('Payment'),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'bonus.payment',
            'res_id': self.payment_id.id,
            'context': {'create': False, 'delete': False},
        }

    def button_make_payment(self):
        if not self:
            raise UserError(_("No bills selected."))

        for bill in self:
            if bill.state != 'approved':
                raise UserError(_("Bill %s is not ready for Payment!" % bill.name))

            if bill.payment_id and bill.payment_id.state != 'cancelled':
                raise UserError(_(
                    "Bill %s already has a payment (%s). Cancel it first."
                ) % (bill.name, bill.payment_id.name))

        payment_lines = []
        seq = 1
        for bill in self:
            for line in bill.farmer_bill_line_ids:
                if line.net_payable <= 0:
                    continue

                payment_lines.append((0, 0, {
                    'sequence': seq,
                    'partner_id': line.producer_id.id,
                    'company_id': line.chilling_center_id.id,
                    'amount': line.net_payable,
                    'bill_id': bill.id,
                    'description': f'Bill Payment for {bill.name} - {line.producer_id.name}'
                }))
                seq += 1

        if not payment_lines:
            raise UserError(_("No payable lines found for the selected bills!"))

        all_centers = self.mapped("chilling_center_ids").ids

        payment = self.env['bonus.payment'].sudo().create({
            'payment_type': 'bill',
            'payment_date': fields.Date.context_today(self),
            'company_id': self.env.company.id,
            'currency_id': self.env.company.currency_id.id,
            'description': f'Bill Payment generated for ',
            'payment_line_ids': payment_lines,
            'bill_ids': [(6, 0, self.ids)],
            'company_ids': [(6, 0, all_centers)]
        })

        self.write({'payment_id': payment.id})

        return {
            'name': _('Bill Payment'),
            'type': 'ir.actions.act_window',
            'res_model': 'bonus.payment',
            'view_mode': 'form',
            'res_id': payment.id,
            'target': 'current',
        }
