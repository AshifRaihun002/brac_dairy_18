from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class RFQOrders(models.Model):
    _inherit = 'request.for.quotation'

    quotation_line_count = fields.Integer(
        string="Quotation Order", compute='compute_quotation_line_ids', default=0
    )
    cs_line_count = fields.Integer(
        string="Comparative Statement", compute='compute_cs_line_ids', default=0
    )
    quotation_order_ids = fields.One2many(
        comodel_name='cs.quotation.order', inverse_name='rfq_id',
        string="Quotation Order", copy=False, auto_join=True, tracking=True
    )

    def close_quotation(self):
        self.ensure_one()
        self.state = 'closed'

    def compute_quotation_line_ids(self):
        for record in self:
            record.quotation_line_count = self.env['cs.quotation.order'].search_count(
                [('rfq_id', '=', self.id)])

    def compute_cs_line_ids(self):
        for record in self:
            record.cs_line_count = self.env['comparative.statement'].search_count(
                [('rfq_id', '=', self.id)]
            )

    def generate_cs(self):
        for record in self:
            cs_lines = []
            for rfq_line in record.line_ids:
                quotation_order_lines = self.env['cs.quotation.order.vendor'].search([('lot_id', '=', rfq_line.id)])

                cs_lines.extend(
                    (0, 0, {
                        'vendor_id': qol.cs_quotation_order_ids.vendor_id.id,
                        'partner_ref': qol.cs_quotation_order_ids.partner_ref,
                        'rfq_id': record.id,
                        'rfq_line_id': rfq_line.id,
                        'expected_delivery_date': qol.cs_quotation_order_ids.expected_delivery_date,
                        'payment_terms': qol.cs_quotation_order_ids.payment_terms,
                        'vat_and_ait': qol.vat_and_ait,
                        'vendor_specification': qol.vendor_specification,
                        'price_unit': qol.price_unit,
                        'local_price_unit_currency_id': qol.local_price_unit_currency_id.id,
                        'foreign_price_unit': qol.foreign_price_unit,
                        'foreign_price_unit_currency_id': qol.foreign_price_unit_currency_id.id,
                        'price_subtotal': qol.price_subtotal,
                        'foreign_price_subtotal': qol.foreign_price_subtotal,
                        'product_qty': rfq_line.product_uom_qty,
                        'qo_line': qol.id
                    }) for qol in quotation_order_lines if qol.cs_quotation_order_ids.state == 'done'
                )
            cs_vals = {
                'request_by_id': self.env.user.id,
                'rfq_id': record.id,
                'quotation_ids': cs_lines,
            }
            cs = self.env['comparative.statement'].sudo().create(cs_vals)
            cs.update_position()

    def action_get_quotation_lines(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Quotation Order',
            'view_mode': 'list,form',
            'res_model': 'cs.quotation.order',
            'domain': [('rfq_id', '=', self.id)],
            'context': "{'create': False}"
        }

    def action_get_cs_lines(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Comparative Statement',
            'view_mode': 'list,form',
            'res_model': 'comparative.statement',
            'domain': [('rfq_id', '=', self.id)],
            'context': "{'create': False}"
        }

    def submit_quotation(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Submit Quotation'),
            'res_model': 'cs.quotation.order',
            'target': 'current',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_rfq_id': self.id,
                'default_qo_vender_ids': [(0, 0, {
                    'rfq_id': self.id,
                    'lot_id': line.id,
                    'product_id': line.product_id.id,
                    'specification': line.specification,
                    'product_qty': line.product_uom_qty,
                    'unit_of_measure': line.uom_id.id,
                    'price_unit': 0.0,
                    'price_subtotal': 0.0,
                    'requisition_line_id': line.requisition_line_id.id
                }) for line in self.line_ids]
            }
        }
