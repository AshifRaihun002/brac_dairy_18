from odoo import api, fields, models, _
from odoo.exceptions import UserError
from datetime import timedelta, date
import logging

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    is_producer_service = fields.Boolean(string='Producer Service Sale', default=False)
    producer_service_type = fields.Selection([('loan', 'Can Loan'), ('passbook', 'Passbook Sale'),
                                              ('cattle_feed', 'Cattle Feed'), ('vaccine', 'Vaccine'),
                                              ('milk_procurement_products', 'Milk Procurement Products'),
                                              ('deworming', 'Deworming'), ('ai', 'AI'), ('medicine', 'Medicine')],
                                               string='Service Type', tracking=True)
    adjustment_type = fields.Selection([('cash', 'Cash'), ('milk_bill', 'Milk Bill')], string='Adjustment Type', tracking=True)
    total_month = fields.Integer(string='Total Month', tracking=True, default=1)
    is_installment_generated = fields.Boolean(string='Installment Generated', default=False)
    installment_ids = fields.One2many('producer.service.installment', 'sale_order_id', string='Installments')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('is_producer_service'):
                vals['name'] = self.env['ir.sequence'].next_by_code('sale.order.producer.service') or _('New')

        return super(SaleOrder, self).create(vals)

    def button_generate_installment(self):
        self.ensure_one()

        if not self.is_producer_service or self.producer_service_type != 'loan':
            raise UserError(_("This order is not a producer service loan!"))

        if self.total_month <= 0:
            raise UserError(_("Total months must be greater than 0."))

        if self.amount_total <= 0:
            raise UserError(_("Order amount must be greater than 0."))

        self.installment_ids.unlink()

        total_weeks = self.total_month * 4  # strictly 4 weeks per month
        base_amount = round(self.amount_total / total_weeks, 2)

        installments = []
        total_created = 0.0
        current_date = self.date_order.date() if self.date_order else fields.Date.today()

        for week in range(total_weeks):
            if week == total_weeks - 1:
                amount = round(self.amount_total - total_created, 2)
            else:
                amount = base_amount
                total_created += amount

            installments.append({
                'sale_order_id': self.id,
                'partner_id': self.partner_id.id,
                'date': current_date,
                'amount': amount,
                'remaining_amount': amount,
                'status': 'not_adjusted',
            })

            current_date += timedelta(days=7)

            if (week + 1) % 4 == 0:
                if current_date.month == 12:
                    current_date = date(current_date.year + 1, 1, 1)
                else:
                    current_date = date(current_date.year, current_date.month + 1, 1)

        self.env['producer.service.installment'].sudo().create(installments)
        self.is_installment_generated = True

    def action_confirm(self):
        res = super(SaleOrder, self).action_confirm()
        for order in self:
            if order.is_producer_service:
                if order.producer_service_type == 'loan' and not order.installment_ids:
                    raise UserError(_("Please generate installment first!"))
                if order.producer_service_type == 'loan' and not order.partner_id.loan_account_id:
                    raise UserError(_("Please set a loan account for farmer!"))

                if order.picking_ids:
                    for picking in order.picking_ids:
                        try:
                            picking.sudo().button_validate()
                        except Exception as e:
                            _logger.warning(
                                "Error while validating transfer %s for order %s: %s",
                                picking.name, order.name, str(e)
                            )
                            continue

                    try:
                        invoice = order._create_invoices()
                        if invoice:
                            invoice.sudo().action_post()
                    except Exception as e:
                        _logger.warning(
                            "Error while creating/posting invoice for order %s: %s",
                            order.name, str(e)
                        )
                        continue
                else:
                    _logger.warning(
                        "Order %s cannot create invoice because some transfers are not in 'Done' stage!",
                        order.name
                    )
                    continue

        return res

    def _prepare_invoice(self):
        invoice_vals = super()._prepare_invoice()

        invoice_vals.update({
            'sale_order_id': self.id,
        })

        if self.is_producer_service and self.producer_service_type == 'loan' and self.installment_ids:
            invoice_vals.update({
                'installment_ids': [(6, 0, self.installment_ids.ids)],
                'loan_account_id': self.partner_id.loan_account_id.id
            })

        return invoice_vals


class ProducerServiceInstallment(models.Model):
    _name = 'producer.service.installment'
    _description = 'Producer Service Installment'

    sale_order_id = fields.Many2one('sale.order', string="Sale Order")
    partner_id = fields.Many2one('res.partner', string="Farmer", related='sale_order_id.partner_id', store=True)
    amount = fields.Float(string="Amount", default=0.0)
    adjusted_amount = fields.Float(string="Adjusted Amount", default=0.0)
    remaining_amount = fields.Float(string="Remaining Amount", default=0.0, compute='_compute_remaining_amount', store=True)
    date = fields.Date(string="Date")
    status = fields.Selection([('adjusted', 'Adjusted'), ('partially_adjusted', 'Partially Adjusted'),
                               ('not_adjusted', 'Not Adjusted')], string='Status', default='not_adjusted',
                              compute='_compute_status', store=True)
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center", related='sale_order_id.company_id',
                                         store=True)
    producer_service_type = fields.Selection(related='sale_order_id.producer_service_type', store=True)
    account_move_id = fields.Many2one('account.move', string="Account Move") # inverse field of one2many in invoice
    adjustment_move_id = fields.Many2one('account.move', string="Adjustment Journal Entry")

    @api.depends('amount', 'adjusted_amount')
    def _compute_remaining_amount(self):
        for line in self:
            line.remaining_amount = line.amount - line.adjusted_amount

    @api.depends('adjusted_amount', 'amount')
    def _compute_status(self):
        for installment in self:
            if installment.adjusted_amount == installment.amount:
                installment.status = 'adjusted'
            elif installment.adjusted_amount > 0:
                installment.status = 'partially_adjusted'
            else:
                installment.status = 'not_adjusted'


class AccountMove(models.Model):
    _inherit = 'account.move'

    installment_ids = fields.One2many('producer.service.installment', 'account_move_id', string='Installments')
    sale_order_id = fields.Many2one('sale.order', string="Sale Order")
    is_producer_service = fields.Boolean(related='sale_order_id.is_producer_service', store=True, string="Producer Service?")
    producer_service_type = fields.Selection(related='sale_order_id.producer_service_type', store=True, string="Service Type")
    adjustment_type = fields.Selection(related='sale_order_id.adjustment_type', store=True, string="Adjustment Type")
    producer_service_installment_id = fields.Many2one('producer.service.installment', string="Producer Service Installment")
    is_adjusted_with_bill = fields.Boolean(string="Is Adjusted with Bill", default=False)
    adjustment_move_id = fields.Many2one('account.move', string="Adjustment Journal Entry") # used to track the adjustment of producer service
    loan_account_id = fields.Many2one('account.account', string="Loan Account")

    def action_post(self):
        res = super(AccountMove, self).action_post()
        for move in self:
            if move.is_producer_service and move.producer_service_type == 'loan':
                receivable_line = move.line_ids.filtered(
                    lambda aml: aml.account_id.account_type == 'asset_receivable')[:1]
                if receivable_line:
                    receivable_line.sudo().write({'account_id': move.loan_account_id.id})

        return res


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    producer_service_installment_id = fields.Many2one('producer.service.installment', string="Producer Service Installment Reference")


class ResPartner(models.Model):
    _inherit = 'res.partner'

    loan_account_id = fields.Many2one('account.account', string="Loan Account")


class ProducerService(models.Model):
    _name = 'producer.service'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Producer Service'


    name = fields.Char(string="Producer Service Reference", required=True, copy=False, readonly=True, default='New')
    partner_id = fields.Many2one('res.partner', string="Farmer", tracking=True)
    producer_code = fields.Char(string="Producer Code", tracking=True, related='partner_id.chilling_center_producer_code',
                                store=True)
    date = fields.Date(string="Date", tracking=True)
    disease = fields.Char(string="Disease", tracking=True)
    treatment = fields.Char(string="Treatment", tracking=True)
    employee_id = fields.Many2one('hr.employee', string="Veterinary Surgeon", tracking=True)
    warehouse_id = fields.Many2one('stock.warehouse', string="Collection Point", tracking=True,
                                   domain=[('is_collection_point', '=', True)])
    company_id = fields.Many2one('res.company', string="Chilling Center", tracking=True,
                                         related='warehouse_id.company_id', store=True)
    area_id = fields.Many2one('area.area', string="Area", tracking=True, related='company_id.area_id', store=True)
    region_id = fields.Many2one('region.region', string="Region", tracking=True, related='area_id.region_id', store=True)
    remarks = fields.Html(string="Remarks")
    state = fields.Selection([('draft', 'Draft'), ('confirm', 'Confirmed')], string="Status", default='draft', tracking=True)

    def button_confirm(self):
        for rec in self:
            if rec.state == 'draft':
                rec.state = 'confirm'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                company_id = vals.get('company_id') or self.company_id.id
                vals['name'] = self.env['ir.sequence'].with_company(company_id).next_by_code(
                    'producer.service', ) or 'New'

        return super(ProducerService, self).create(vals_list)

    def unlink(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_("Producer Service can only be deleted in draft state."))

        return super(ProducerService, self).unlink()


