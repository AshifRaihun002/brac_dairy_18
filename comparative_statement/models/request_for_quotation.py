from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError


class RFQOrders(models.Model):
    _inherit = 'request.for.quotation'

    quotation_line_count = fields.Integer(string="QO Line Count", compute='compute_quotation_line_ids', default=0)
    cs_line_count = fields.Integer(string="Comparative Statement", compute='compute_cs_line_ids', default=0)
    cs_ids = fields.One2many('comparative.statement', 'rfq_id', string='CS', copy=False)
    quotation_order_ids = fields.One2many(
        comodel_name='quotation.order', inverse_name='rfq_id',
        string="Quotation Order", copy=False, auto_join=True, tracking=True
    )
    late_submission_log_ids = fields.One2many(
        'late.quotation.submission.log', 'rfq_id', string='Late Submission Logs'
    )
    quotation_state = fields.Selection([

            ('draft', 'Draft'),
            ('confirm', 'Confirm'),
            ('technical_evaluation', "Pending For Negotiation"),
            ('done', "Approved"),
            ('cancel', 'Rejected'),
        ], default='draft', string='Quotation Status', tracking=True, compute='_compute_quotation_state',
        store=True,)

    @api.depends('quotation_order_ids', 'quotation_order_ids.state')
    def _compute_quotation_state(self):
        # Define state priority (highest number = highest priority)
        state_priority = {
            'done': 5,  # Approved - Highest priority
            'technical_evaluation': 4,  # Technical Evaluation
            'confirm': 3,  # Confirm
            'draft': 2,  # Draft
            'cancel': 1  # Rejected - Lowest priority
        }

        for record in self:
            if record.quotation_order_ids:
                # Get all states from quotation orders
                states = record.quotation_order_ids.mapped('state')

                highest_priority_state = max(states, key=lambda state: state_priority.get(state, 0))
                record.quotation_state = highest_priority_state
            else:
                record.quotation_state = 'draft'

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
                [('rfq_id', '=', self.id), '|', ('active','=',False),('active','=',True)]
            )

    def prepare_cs_product_lines(self, rfq, quotations_ids):
        """Prepare the product lines for the Comparative Statement."""
        cs_product_lines = []
        for quotation in rfq.quotation_order_ids:
            if quotation.state != 'done':
                continue
            cs_product_lines.extend((0, 0, {
                'vendor_id': qol.qo_partner_id.id,
                'partner_ref': quotation.partner_ref,
                'rfq_id': rfq.id,
                'rfq_line_id': qol.lot_id.id,
                'expected_delivery_days': quotation.expected_delivery_days,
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
                'qo_line': qol.id,
                'remark': qol.remark,
            }) for qol in quotation.qo_vender_ids if qol.is_addition_cost == False)

        return cs_product_lines

    def generate_cs(self):
        for rfq in self:
            if any(cs_id.state == 'done' for cs_id in rfq.cs_ids):
                raise UserError(_("This Comparative Statement has already been approved."))
            # Check if a Comparative Statement already exists for this RFQ
            existing_cs = self.env['comparative.statement'].sudo().search(
                [('rfq_id', '=', rfq.id)], limit=1, order="id desc"
            )
            if existing_cs and existing_cs.state == 'done':
                # check if the Comparative Statement has already been approved
                raise UserError(_("This Comparative Statement has already been approved."))

            approved_quotations = rfq.quotation_order_ids.filtered(lambda q: q.state == 'done')
            if not approved_quotations:
                raise UserError(_("No approved quotations available for generating a Comparative Statement."))

            # Prepare product lines for Comparative Statement
            cs_product_lines = self.prepare_cs_product_lines(rfq, approved_quotations)
            if not cs_product_lines:
                raise UserError(_("No product lines available for generating a Comparative Statement."))

            if existing_cs:
                existing_cs.quotation_ids.unlink()
                existing_cs.sudo().write({'quotation_ids': cs_product_lines})
                cs_record = existing_cs
            else:
                cs_record = self.env['comparative.statement'].sudo().create({
                    'rfq_id': rfq.id,
                    'quotation_ids': cs_product_lines,
                    'purchase_type': rfq.purchase_type,
                    'concern_dept': rfq.concern_dept.id,
                })
                cs_record.update_position()

            for qo in rfq.quotation_order_ids:
                qo.write({'cs_id': cs_record.id})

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
            'domain': [('rfq_id', '=', self.id),'|', ('active','=',False),('active','=',True)],
            'context': "{'create': False}"
        }

    def submit_quotation(self):
        self.ensure_one()
        if self.cs_ids and self.cs_ids.state == 'done':
            raise UserError(_("This Comparative Statement has already been approved."))
        current_datetime = fields.Datetime.now()
        is_late_submission = False

        # if self.tender_submission_date and current_datetime > self.tender_submission_date:
        #     # Check if user is in the allowed group to submit after deadline
        #     if not self.env.user.has_group('brac_procurement.group_rfq_manager'):
        #         raise UserError(
        #             _("Quotation submission deadline has passed. You cannot submit quotations after the deadline."))
        #     is_late_submission = True

        return {
            'type': 'ir.actions.act_window',
            'name': _('Submit Quotation'),
            'res_model': 'quotation.order',
            'target': 'current',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_rfq_id': self.id,
                'default_technical_partner_id': self.technical_partner_id.id,
                'default_qo_vender_ids': [(0, 0, {
                    'rfq_id': self.id,
                    'lot_id': line.id,
                    'product_id': line.product_id.id,
                    'specification': line.specification,
                    'product_qty': line.product_uom_qty,
                    'unit_of_measure': line.uom_id.id,
                    'price_unit': 0.0,
                    'price_subtotal': 0.0,
                    'requisition_line_id': line.requisition_line_id.id if line.requisition_line_id else None,
                }) for line in self.line_ids]
            }
        }

    def action_open_price_negotiation_wizard(self):
        """Open price negotiation wizard for all quotation orders of this RFQ"""
        # Check if there are any quotation orders
        if not self.quotation_order_ids:
            raise ValidationError(_("No quotation orders found for this RFQ."))

        # Gather all quotation lines from all quotation orders of this RFQ
        all_quotation_lines = self.quotation_order_ids.mapped('qo_vender_ids')

        if not all_quotation_lines:
            raise ValidationError(_("No quotation lines found for this RFQ."))

        # Filter negotiable lines (exclude lines with CS in 'done' state)
        negotiable_lines = []
        non_negotiable_products = []
        negotiable_lines_status = {}

        for qo_line in all_quotation_lines:
            # Skip if line doesn't have required fields
            if not qo_line.id or not qo_line.product_id:
                continue

            css = self.env['comparative.statement'].search(
                [('rfq_line_id', '=', qo_line.lot_id.id if qo_line.lot_id else False), ('state', '!=', 'cancel')]
            )
            if any(cs.state == 'done' for cs in css) and not qo_line.is_addition_cost:
                non_negotiable_products.append(qo_line.product_id.name)
            elif qo_line.is_addition_cost:
                continue
            else:
                negotiable_lines.append(qo_line.id)
                negotiable_lines_status[qo_line.id] = css[:1].state if css else 'not_available'

        # If no negotiable lines found, show error
        if not negotiable_lines:
            raise ValidationError(
                _('Price negotiation cannot proceed because all comparative statements are already approved for all quotation orders in this RFQ.')
            )

        # Show warning about excluded products
        if non_negotiable_products:
            warning_message = _(
                "The following products have approved comparative statements and are excluded from price negotiation: %s."
            ) % ", ".join(set(non_negotiable_products))
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Products Excluded'),
                    'message': warning_message,
                    'type': 'warning',
                    'sticky': True,
                    'next': {
                        'type': 'ir.actions.act_window',
                        'name': _('Price Negotiation - RFQ'),
                        'res_model': 'price.negotiation.rfq',
                        'target': 'new',
                        'view_mode': 'form',
                        'view_type': 'form',
                        'context': {
                            'default_rfq_id': self.id,
                            'negotiable_lines': negotiable_lines,
                            'negotiable_lines_status': negotiable_lines_status,
                            'group_by_product': True,
                        },
                    }
                }
            }

        # Open the RFQ Price Negotiation wizard
        return {
            'type': 'ir.actions.act_window',
            'name': _('Price Negotiation - RFQ'),
            'res_model': 'price.negotiation.rfq',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_rfq_id': self.id,
                'negotiable_lines': negotiable_lines,
                'negotiable_lines_status': negotiable_lines_status,
                'group_by_product': True,
            },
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