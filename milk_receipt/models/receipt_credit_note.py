from odoo import models, fields, api, _


class ReceiptCreditNoteLine(models.Model):
    _name = 'receipt.credit.note.line'
    _description = 'Receipt Credit Note Line'
    receipt_credit_note_id = fields.Many2one('receipt.credit.note', string='Receipt Credit Note')
    date = fields.Date(string='Date')
    name = fields.Char(string='Name')
    quantity = fields.Float(string='Quantity')
    unit_price = fields.Float(string='Unit Price')
    amount = fields.Float(string='Amount')


class ReceiptCreditNote(models.Model):
    _name = 'receipt.credit.note'
    _description = 'Receipt Credit Note'

    line_ids = fields.One2many('receipt.credit.note.line', 'receipt_credit_note_id', string='Receipt Credit Note Lines')
    name = fields.Char(string='Name', default='New', copy=False)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
    ], string='State', default='draft')
    from_date = fields.Date(string='From Date')
    to_date = fields.Date(string='To Date')
    quantity = fields.Float(string='Quantity')
    total_amount = fields.Float(string='Total Amount')
    unloading_ids = fields.Many2many('milk.unloading', string='Unloading')
    vendor_bill_ids = fields.Many2many('account.move', string='Vendor Bill')

    def action_generate(self):
        unloade_sudo = self.env['milk.unloading'].sudo()
        for record in self:
            record.line_ids.unlink()
            unloading_ids = unloade_sudo.search(
                [('date', '>=', record.from_date), ('date', '<=', record.to_date), ('state', 'in', ['validate'])])
            vendor_bill_ids = unloading_ids.vendor_bills
            record.unloading_ids = unloading_ids
            for bills in vendor_bill_ids:
                record.line_ids.create({
                    'date': bills.date,
                    'name': bills.name,
                    'amount': bills.amount_residual,
                    'quantity': sum(bills.invoice_line_ids.mapped('quantity')),
                    'unit_price': bills.amount_residual/sum(bills.invoice_line_ids.mapped('quantity')),

                })
            record.quantity = sum(line.quantity for line in record.line_ids)
            record.total_amount = sum(line.amount for line in record.line_ids)


    def action_confirm(self):
        for record in self:
            record.state = 'confirm'
