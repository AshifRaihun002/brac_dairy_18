from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError


class RFQOrders(models.Model):
    _inherit = 'request.for.quotation'

    quotation_line_count = fields.Integer(
        string="Quotation Order", compute='compute_quotation_line_ids', default=0
    )
    cs_line_count = fields.Integer(
        string="Comparative Statement", compute='compute_cs_line_ids', default=0
    )
    quotation_order_ids = fields.One2many(
        comodel_name='quotation.order', inverse_name='rfq_id',
        string="Quotation Order", copy=False, auto_join=True, tracking=True
    )
    late_submission_log_ids = fields.One2many(
        'late.quotation.submission.log',
        'rfq_id',
        string='Late Submission Logs'
    )

    def close_quotation(self):
        self.ensure_one()
        self.state = 'closed'

    def compute_quotation_line_ids(self):
        for record in self:
            record.quotation_line_count = self.env['quotation.order'].search_count(
                [('rfq_id', '=', self.id)])

    def compute_cs_line_ids(self):
        for record in self:
            record.cs_line_count = self.env['comparative.statement'].search_count(
                [('rfq_id', '=', self.id)]
            )

    def prepare_cs_product_lines(self, rfq):
        """Prepare the product lines for the Comparative Statement."""
        cs_product_lines = []
        for quotation in rfq.quotation_order_ids:
            cs_product_lines.extend((0, 0, {
                'vendor_id': qol.qo_partner_id.id,
                'partner_ref': quotation.partner_ref,
                'rfq_id': rfq.id,
                'rfq_line_id': qol.lot_id.id,
                'expected_delivery_date': quotation.expected_delivery_date,
                'payment_terms': quotation.payment_terms,
                'vat_and_ait': qol.vat_and_ait,
                'vendor_specification': qol.vendor_specification,
                'price_unit': qol.price_unit,
                'local_price_unit_currency_id': qol.local_price_unit_currency_id.id,
                'foreign_price_unit': qol.foreign_price_unit,
                'foreign_price_unit_currency_id': qol.foreign_price_unit_currency_id.id,
                'price_subtotal': qol.price_subtotal,
                'foreign_price_subtotal': qol.foreign_price_subtotal,
                'product_qty': qol.product_qty,
                'qo_line': quotation.id,
                'remark': qol.remark,
            }) for qol in quotation.qo_vender_ids if qol.is_addition_cost == False)

        return cs_product_lines

    def generate_cs(self):
        for rfq in self:
            # Check if a Comparative Statement already exists for this RFQ
            existing_cs = self.env['comparative.statement'].sudo().search(
                [('rfq_id', '=', rfq.id)], limit=1, order="id desc"
            )

            if existing_cs.state == 'done':
                # check if the Comparative Statement has already been approved
                raise UserError(_("This Comparative Statement has already been approved."))

            approved_quotations = rfq.quotation_order_ids.filtered(lambda q: q.state == 'done')

            if not approved_quotations:
                raise UserError(_("No approved quotations available for generating a Comparative Statement."))

            # Prepare product lines for Comparative Statement
            cs_product_lines = self.prepare_cs_product_lines(rfq)

            if not cs_product_lines:
                raise UserError(_("No product lines available for generating a Comparative Statement."))

            # Create Comparative Statement
            if existing_cs:
                existing_cs.quotation_ids.unlink()

                existing_cs.sudo().write({
                    'quotation_ids': cs_product_lines,
                })
            else:
                cs = self.env['comparative.statement'].sudo().create({
                    'rfq_id': rfq.id,
                    'quotation_ids': cs_product_lines,
                })
            for qo in rfq.quotation_order_ids:
                    qo.cs_id = cs.id

    # def generate_cs(self):
    #     for record in self:
    #         cs_lines = []
    #         for rfq_line in record.line_ids:
    #
    #             quotation_order_lines = self.env['quotation.line'].search(
    #                 ['|', ('lot_id', '=', rfq_line.id), ('rfq_id', '=', record.id)]
    #             )
    #
    #             cs_lines.extend(
    #                 (0, 0, {
    #                     'vendor_id': qol.cs_quotation_order_ids.vendor_id.id,
    #                     'partner_ref': qol.cs_quotation_order_ids.partner_ref,
    #                     'rfq_id': record.id,
    #                     'rfq_line_id': rfq_line.id,
    #                     'expected_delivery_date': qol.cs_quotation_order_ids.expected_delivery_date,
    #                     'payment_terms': qol.cs_quotation_order_ids.payment_terms,
    #                     'vat_and_ait': qol.vat_and_ait,
    #                     'vendor_specification': qol.vendor_specification,
    #                     'price_unit': qol.price_unit,
    #                     'local_price_unit_currency_id': qol.local_price_unit_currency_id.id,
    #                     'foreign_price_unit': qol.foreign_price_unit,
    #                     'foreign_price_unit_currency_id': qol.foreign_price_unit_currency_id.id,
    #                     'price_subtotal': qol.price_subtotal,
    #                     'foreign_price_subtotal': qol.foreign_price_subtotal,
    #                     'product_qty': rfq_line.product_uom_qty,
    #                     'qo_line': qol.id,
    #                     'remark': qol.remark,
    #                 }) for qol in quotation_order_lines if qol.cs_quotation_order_ids.state == 'done'
    #             )
    #         cs_vals = {
    #             'request_by_id': self.env.user.id,
    #             'rfq_id': record.id,
    #             'quotation_ids': cs_lines,
    #         }
    #         cs = self.env['comparative.statement'].sudo().create(cs_vals)
    #         for qo in record.quotation_order_ids:
    #             qo.cs_id = cs.id
    #         cs.update_position()

    def action_get_quotation_lines(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Quotation Order',
            'view_mode': 'list,form',
            'res_model': 'quotation.order',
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
        self.ensure_one()
        current_datetime = fields.Datetime.now()
        is_late_submission = False

        if self.tender_submission_date and current_datetime > self.tender_submission_date:
            # Check if user is in the allowed group to submit after deadline
            if not self.env.user.has_group('brac_procurement.group_rfq_manager'):
                raise UserError(
                    _("Quotation submission deadline has passed. You cannot submit quotations after the deadline."))
            is_late_submission = True
            # You can call a warning method here if needed
            # self.late_submission_warning()

        return {
            'type': 'ir.actions.act_window',
            'name': _('Submit Quotation'),
            'res_model': 'quotation.order',
            'target': 'current',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_rfq_id': self.id,
                'default_is_late_submission': is_late_submission,  # Pass late submission flag
                'default_late_submission_date': current_datetime if is_late_submission else False,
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


class LateQuotationSubmissionLog(models.Model):
    _name = 'late.quotation.submission.log'
    _description = 'Late Quotation Submission Log'
    _order = 'submission_date desc'

    rfq_id = fields.Many2one('request.for.quotation', string='RFQ', required=False,ondelete='cascade')
    quotation_order_id = fields.Many2one('quotation.order', string='Quotation Order', required=True)
    vendor_id = fields.Many2one('res.partner', string='Vendor', required=True)
    submission_deadline = fields.Datetime(string='Submission Deadline', required=True)
    actual_submission_date = fields.Datetime(string='Actual Submission Date', required=True)
    submitted_by_user_id = fields.Many2one('res.users', string='Submitted By', required=True)
    submission_date = fields.Datetime(string='Log Date', default=fields.Datetime.now)
    reason = fields.Text(string='Reason for Late Submission')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

class QuotationOrderLine(models.Model):
    _inherit = 'request.for.quotation.line'

    quotation_line_ids = fields.One2many('quotation.line', 'lot_id', string='Quotation Lines')