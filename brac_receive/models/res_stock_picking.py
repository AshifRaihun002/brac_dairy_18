from odoo import api, fields, models, _


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    quote_id = fields.Many2one(related='purchase_id.quotation_order_id', store=True)
    quote_date = fields.Datetime(related='quote_id.create_date', string='Quote Date', store=True)
    purchase_type = fields.Selection(related='purchase_id.purchase_type', store=True)
    gate_entry_no = fields.Char(string='Gate Entry No.', required="picking_type_code != 'incoming'")
    gate_entry_date = fields.Datetime(string='Gate Entry Date', required="picking_type_code != 'incoming'")
    name_of_transporter = fields.Char(string='Name of the Transporter')
    transport_category = fields.Many2one('transport.category', string='Transport Category')
    vat_challan_no = fields.Char(sting='VAT Challan No.', required="picking_type_code != 'incoming'")
    invoice_number = fields.Char(sting='Invoice Number', required="picking_type_code != 'incoming'")
    invoice_date = fields.Date(sting='Invoice Date', required="picking_type_code != 'incoming'")
    manufacturer_id = fields.Many2one('res.partner', string='Manufacturer')
    insfaction_date = fields.Date(sting='Invoice Date', default=fields.Date.today(), required="picking_type_code != 'incoming'")
    vehicle_number = fields.Char(sting='Vehicle Number')
    way_bill_no = fields.Char(sting='Way Bill No.')
    way_bill_date = fields.Date(sting='Way Bill Date.')
    dc_no = fields.Char(sting='DC No.', required="picking_type_code != 'incoming'")
    dc_date = fields.Date(sting='Invoice Date')
    file_no = fields.Char(sting='File No.')
    vendor_rating = fields.Selection(
        [
            ('1', '⭐ 1 Star'),
            ('2', '⭐⭐ 2 Stars'),
            ('3', '⭐⭐⭐ 3 Stars'),
            ('4', '⭐⭐⭐⭐ 4 Stars'),
            ('5', '⭐⭐⭐⭐⭐ 5 Stars'),
        ], copy=False, default='5')


class TransportCategory(models.Model):
    _name = 'transport.category'
    _description = 'Transport Category'

    name = fields.Char(string='Name')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
