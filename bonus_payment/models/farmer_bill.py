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
        self.ensure_one()

        if self.payment_id and self.payment_id.state != 'cancelled':
            raise UserError(_("Please cancel the existing payment first. Then create new Payment!"))

        payment_lines = []
        seq = 1
        for line in self.farmer_bill_line_ids:
            if line.net_payable <= 0:
                continue

            payment_lines.append((0, 0, {
                'sequence': seq,
                'partner_id': line.producer_id.id,
                'company_id': line.chilling_center_id.id,
                'amount': line.net_payable,
                'description': f'Bill Payment for {self.name} - {line.producer_id.name}'
            }))
            seq += 1

        if not payment_lines:
            raise UserError(_("No payable lines found for this bill."))

        payment = self.env['bonus.payment'].sudo().create({
            'payment_type': 'bill',
            'payment_date': fields.Date.context_today(self),
            'company_id': self.env.company.id,
            'currency_id': self.env.company.currency_id.id,
            'description': f'Bill Payment generated from Farmer Bill {self.name}',
            'payment_line_ids': payment_lines,
            'bill_id': self.id,
        })

        self.payment_id = payment.id

        self.sudo().message_post(body=_("Bill payment %s created successfully!") % payment.name)

        return {
            'name': _('Bill Payment'),
            'type': 'ir.actions.act_window',
            'res_model': 'bonus.payment',
            'view_mode': 'form',
            'res_id': payment.id,
            'target': 'current',
        }
