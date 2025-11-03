import re
from markupsafe import Markup
from datetime import date, datetime, timedelta

from odoo import api, fields, models, SUPERUSER_ID, _
from odoo.exceptions import ValidationError, UserError
from odoo.tools.float_utils import float_compare

from ..utils import utils


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    procurement_method = fields.Selection([
        ('quotation_method', 'Quotation Method'),
        ('framework_purchase', 'Framework Purchase'),
        ('direct_purchase', 'Direct Purchase'),
        ('ltm', 'LTM'),
        ('dp-ss', 'DP-SS'),
        ('otm', 'OTM'),
    ], string='Procurement Method', tracking=True, required=True, default='quotation_method'
    )
    purchase_type = fields.Selection(
        [
            ('local', 'Local Purchase'),
            ('central', 'HO'),
            ('factory', 'Factory')
        ], string='Purchase Type', default='central', required=True
    )
    purchase_process = fields.Selection(
        [
            ('local_purchase', 'Local'),
            ('foreign_purchase', 'Foreign')
        ], string='Currency Type', default='local_purchase', required=True
    )
    delivery_days = fields.Integer(string="Delivery Days", store=True)
    payment_days = fields.Integer(string="Payment Days", store=True)
    delivery_place = fields.Char(string="Delivery Place", store=True)
    company_person_id = fields.Many2one('hr.employee', string='Company Contract Person', tracking=True, store=True)
    rfq_id = fields.Many2one('request.for.quotation', string='RFQ ID', store=True, tracking=True)
    price_history_ids = fields.One2many('purchase.order.line.price.history', 'po_id', string='Price History')
    procurement_id = fields.Many2one(
        comodel_name='procurement.process', string='Procurement Process Ref', ondelete='set null'
    )

    period_type = fields.Selection([
        ('days', "Days"),
        ('months', "Months"),
        ('years', "Years"),
    ], default='days', string="Period", tracking=True, required=False, readonly=False)

    terms_and_condition_id = fields.Many2one(
        'po.terms.condition', string="Purchase Terms & Condition", store=True, tracking=True
    )
    description = fields.Html(string='Description', store=True)

    po_approval_history_ids = fields.One2many(
        comodel_name='po.approval.history', inverse_name='po_id', string="Approval History", copy=True, auto_join=True
    )
    concern_dept = fields.Many2one('hr.department', string='Concern Department', readonly=False, domain="[('is_procurement', '=', True)]")

    delivery_schedule_ids = fields.One2many(
        comodel_name='purchase.delivery.schedule', inverse_name='purchase_id', string="Delivery Schedules", copy=True
    )

    approval_config_id = fields.Many2one(
        'approval.config', string='Approval TOA',
        domain="[('approval_type', '=', 'po'), ('approval_subtype', '=', purchase_type), ('company_id', '=', company_id), ('approval_dept', '=', concern_dept)]", copy=False
    )
    stage_id = fields.Many2one(
        "approval.line", "Approval Stage", copy=False, tracking=True,
        domain="[('config_id', '=', approval_config_id), ('config_id', '!=', False)]",
    )

    framework_agreement_id = fields.Many2one('framework.agreement', string='Framework Agreement')
    is_user_approver = fields.Boolean(string='Is User Approver', compute='_compute_is_user_approver', store=True)
    title = fields.Text(string="Title", help="Report Subject")
    body = fields.Text(string="Message body", help="Report body")
    copy_from_rfq = fields.Boolean(string="Same As RFQ", default=False, tracking=True)
    # is_foreign = fields.Boolean(string='Foreign Purchase/Vendor', default=False, tracking=True)
    local_currency = fields.Float(string="Conversion Rate", default=1.0, tracking=True)
    payment_status = fields.Selection(
        [('unpaid', 'Unpaid'), ('partially_paid', 'Partially Paid'), ('paid', 'Paid')],
        string='Payment Status', compute='_compute_payment_status', store=False
    )

    def action_create_invoice(self):
        # Step 1: Before calling super(), get pickings not yet invoiced
        pickings_to_invoice_per_order = {}

        for order in self:
            # Get pickings that are 'done' and haven't been marked invoiced
            pickings_to_invoice = order.picking_ids.filtered(lambda p: p.state == 'done' and not p.invoice_created)
            pickings_to_invoice_per_order[order.id] = pickings_to_invoice

        # Step 2: Call super() to create the invoice(s)
        res = super().action_create_invoice()

        # Step 3: Now link only the NEW invoice to the new pickings
        for order in self:
            uninvoiced_pickings = pickings_to_invoice_per_order.get(order.id)
            if not uninvoiced_pickings:
                continue

            # Find the newest invoice just created (assuming invoice created during super())
            new_invoice = order.invoice_ids.sorted('create_date', reverse=True)[0]

            # Attach only new pickings to the new invoice
            new_invoice.picking_ids = [(6, 0, uninvoiced_pickings.ids)]

            # Mark these pickings as invoiced
            uninvoiced_pickings.write({'invoice_created': True})

        return res

    def action_rfq_send(self):
        # Call the base implementation
        res = super(PurchaseOrder, self).action_rfq_send()

        # Replace template with your custom one
        ctx = dict(res.get("context", {}))  # copy context to modify safely

        # Replace template with your custom one
        try:
            template_id = self.env['ir.model.data']._xmlid_lookup(
                'brac_procurement.inherit_email_template_purchase_done'
            )[1]
            ctx['default_template_id'] = template_id
        except ValueError:
            raise ValidationError(_("Template not found."))

        # Add CC field
        ctx['default_email_cc'] = (
            self.company_person_id.work_email
            if self.company_person_id and self.company_person_id.work_email
            else False
        )
        res['context'] = ctx
        return res

    def action_open_gift_product_selection(self):
        """Open a wizard to select gift products"""
        return {
            'type': 'ir.actions.act_window',
            'name': 'Select Gift Product',
            'res_model': 'purchase.gift.selection.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_order_id': self.id}
        }

    @api.depends('invoice_ids.state', 'invoice_ids.amount_residual', 'invoice_ids.amount_residual', 'amount_total')
    def _compute_payment_status(self):
        for order in self:
            invoices = order.invoice_ids.filtered(lambda inv: inv.state not in ['draft', 'cancel'])
            total_paid = sum(invoices.mapped('amount_total')) - sum(invoices.mapped('amount_residual'))
            total_due = order.amount_total

            if total_paid == 0:
                order.payment_status = 'unpaid'
            elif total_paid >= total_due:
                order.payment_status = 'paid'
            else:
                order.payment_status = 'partially_paid'

    @api.constrains('amount_total', 'order_line', 'procurement_method')
    def _check_direct_purchase_limits(self):
        for order in self:
            company = order.company_id

            # Only run check if procurement method = 'direct_purchase'
            if order.procurement_method != 'direct_purchase':
                continue

            # Check only if the line-limit feature is active and limit value is set
            if (
                    company.is_direct_purchase_line_limit_active
                    and company.direct_purchase_line_limit
            ):
                for line in order.order_line:
                    if line.price_subtotal > company.direct_purchase_line_limit:
                        raise ValidationError(_(
                            "Line '%s' exceeds the Direct Purchase Line Limit (%.2f)."
                        ) % (line.name, company.direct_purchase_line_limit))

    @api.onchange('approval_config_id')
    def onchange_approval_config_id(self):
        for rec in self:
            if rec.approval_config_id:
                rec.stage_id = self.env["approval.line"].search([
                    ('config_id', '=', rec.approval_config_id.id)
                ], limit=1).id

    @api.onchange('purchase_type', 'concern_dept', 'company_id')
    def _onchange_approval_config_id(self):
        for rec in self:
            domain = [
                ('approval_type', '=', 'po'),
                ('company_id', '=', rec.company_id.id),
                ('approval_subtype', '=', rec.purchase_type),
                ('approval_dept', '=', rec.concern_dept.id),
            ]
            return {'domain': {'approval_config_id': domain}}

    @api.constrains('currency_id')
    def currency_id_need_to_change_for_foreign_currency(self):
        self.ensure_one()
        if self.purchase_process == 'foreign_purchase' and self.currency_id.id == self.env.company.currency_id.id:
            raise ValidationError("Foreign Currency Can not be Company Currency!")

    @api.onchange('local_currency')
    def get_local_and_foreign_currecy(self):
        for rec in self:
            if rec.purchase_process == 'local_purchase':
                continue
            for line in rec.order_line:
                # for local currency
                line.foreign_currency = line.price_unit * rec.local_currency
                # for foreign currency

    @api.onchange('copy_from_rfq')
    def onchange_copy_from_requisition(self):
        for rec in self:
            if rec.copy_from_rfq:
                rec.action_copy_from_rfq()
            else:
                rec.delivery_schedule_ids = [[6, 0, []]]

    @api.depends('stage_id.user_ids')
    def _compute_is_user_approver(self):
        for rec in self:
            is_erp_manager = False
            has_approval_access = self.env.user in rec.stage_id.user_ids

            # Check if the current user is in the 'erp_manager' group
            erp_manager_group = self.env.ref('base.group_erp_manager')
            if erp_manager_group and self.env.user in erp_manager_group.users:
                is_erp_manager = True
            rec.is_user_approver = has_approval_access or is_erp_manager

    @api.model_create_multi
    def create(self, vals_list):
        po = super(PurchaseOrder, self).create(vals_list)
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code(self._name) or '/'
            if po.procurement_id:
                po.procurement_id.po_id = po.id
        return po

    """HTML template replace with dynamic value and make table"""

    @api.onchange('representative_id')
    def _onchange_representative_id(self):
        if self.representative_id:
            # Set the Job Position from the employee's job_id field
            self.representative_designation_id = self.representative_id.job_id

            # Set the Department from the employee's department_id field
            self.representative_department_id = self.representative_id.department_id
        else:
            # Clear the Job Position and Department if no representative is selected
            self.representative_designation_id = False
            self.representative_department_id = False

    """HTML template replace with dynamic value and make table"""

    @staticmethod
    def _render_delivery_date_and_location_table(record):
        """Generate the HTML table from the line_ids records."""
        table_header = """
                <table class="table border table-bordered text-center" border="1">
                    <thead>
                        <tr>
                            <th>Lot</th>
                            <th>Item</th>
                            <th>Quantity</th>
                            <th>Date</th>
                            <th>Location</th>
                            <th>Warehouse</th>
                        </tr>
                    </thead>
                    <tbody>
                """

        table_rows = ""
        for index, line in enumerate(record.delivery_schedule_ids, start=1):
            row = f"""
                    <tr>
                        <td>{line.purchase_order_line.lot_id.lot_number}</td>
                        <td>{line.product_id.name}</td>
                        <td>{line.quantity}</td>
                        <td>{(line.date + timedelta(hours=6)).strftime('%d-%m-%Y')}</td>
                        <td>
                        {line.delivery_place.company_id.name}, {line.delivery_place.partner_id.street}.
                        {line.assign_person.name}, Mobile No.: {line.assign_person.mobile_phone}
                        </td>
                        <td>
                        {line.delivery_place.name}
                        </td>
                    </tr>
                    """
            table_rows += row

        table_footer = """
                    </tbody>
                </table>
                """
        return table_header + table_rows + table_footer

    @staticmethod
    def _render_ps_table(record, table_line):
        """Generate the HTML table from the line_ids records."""
        if not hasattr(record, table_line):
            return ''
        table_header = """
            <table class="table border table-bordered text-center" border="1">
                <thead>
                    <tr>
                        <th>PS No.</th>
                        <th>PS Amount (BDT)</th>
                        <th>PS Date</th>
                    </tr>
                </thead>
                <tbody>
            """

        table_rows = ""
        for index, line in enumerate(record.performance_security_ids):
            row = f"""
                <tr>
                    <td>{line.ps_number}</td>
                    <td>{line.ps_amount}</td>
                    <td>{line.ps_date.strftime('%d-%m-%Y')}</td>
                </tr>
                """
            table_rows += row

        table_footer = """
                </tbody>
            </table>
            """
        return table_header + table_rows + table_footer

    @api.onchange('terms_and_condition_id')
    def update_description(self):
        """Method to extract placeholders, find corresponding field values, and replace them."""
        for record in self:
            template_string = record.terms_and_condition_id.purchase_terms_condition or ""

            # Find all placeholders of the form {{object.field_name}} in the template
            placeholders = re.findall(r'{{\s*object\.(.*?)\s*}}', template_string)

            # Find all table placeholders of the form {{table.line_field_name}} in the template
            table_placeholders = re.findall(r'{{\s*table\.(.*?)\s*}}', template_string)

            # Iterate over placeholders and replace them with corresponding field values
            for placeholder in placeholders:
                field_value = utils.get_model_field_value(record, placeholder)

                # Replace the placeholder with the actual field value
                template_string = template_string.replace(
                    f'{{{{object.{placeholder}}}}}', str(field_value)
                )
            # Iterate over table placeholders and replace them with corresponding table values
            if 'po_ps_table' in table_placeholders:
                table_html = self._render_ps_table(record, 'performance_security_ids')

                template_string = template_string.replace(
                    # here use Markup module to prevent html tag assci value
                    f'{{{{table.po_ps_table}}}}', Markup(table_html)
                )

            if 'delivery_schedule' in table_placeholders:
                table_html = self._render_delivery_date_and_location_table(record)

                template_string = template_string.replace(
                    # here use Markup module to prevent html tag assci value
                    f'{{{{table.delivery_schedule}}}}', Markup(table_html)
                )

            # Save the rendered template to the 'rendered_template' field
            record.description = template_string

    """HTML template replace with dynamic value"""

    def approve_po(self):
        for record in self:
            # Validation: Check if there are any product lines in the purchase order
            if not record.order_line:
                raise ValidationError(_("No products added to the Purchase Order. Please add products to proceed."))

            # Validation: Check if the approval config exists
            approval_config = record.approval_config_id
            if not approval_config:
                raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))

            current_stage_sequence = record.stage_id.sequence

            # Find the next stage based on the current stage's sequence
            next_stage = self.env['approval.line'].sudo().search(
                [
                    ('config_id', '=', approval_config.id),
                    ('sequence', '>', current_stage_sequence),
                ],
                order='sequence asc',  # Ensure it's ascending to get the immediate next stage
                limit=1
            )
            # Prepare history data
            history_data = {
                'action_type': 'authorized',
                'po_id': record.id,
                'stage_id': record.stage_id.id,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now()
            }

            if next_stage and self.env.user in record.stage_id.user_ids:
                # Move to the next stage and update the state to 'approval_pending'
                record.write({'stage_id': next_stage.id})
                record.order_line.state = 'draft'

                # Create the approval history record
                self.env['po.approval.history'].create(history_data)
            elif next_stage and self.env.user not in next_stage.user_ids:
                raise UserError(_("You are not allowed to approve this stage."))

            elif record.state in ('draft', 'sent'):
                # Mark the purchase order as approved
                record.button_confirm()
                self.write({'state': 'purchase', 'priority': '0'})

                # Create the approval history record
                self.env['po.approval.history'].create(history_data)
            else:
                # If no next stage remains, raise an error
                raise ValidationError(_("No Approval Remaining"))

    def send_back_note(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Send Back Note'),
            'res_model': 'sent.back.wizard.po',  # The wizard model name remains the same
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                # 'default_model_name': self._name,  # Pass the model name dynamically
                'po_id': self.id,  # Pass the current record ID dynamically
            },
        }

    def _create_picking(self):
        """custom the _create_picking based on delivery schedule for brac odoo purchase order if the order has delivery
        schedule then create picking based on the schedule
        """
        StockPicking = self.env['stock.picking']

        # Iterate over each purchase order
        for order in self:
            # Check for order state 'purchase' or 'done'
            if order.state not in ('purchase', 'done'):
                continue

            # If the order contains products that are either storable or consumable
            if not any(product.type in ['product', 'consu'] for product in order.order_line.product_id):
                continue

            # Ensure that the correct company is set
            order = order.with_company(order.company_id)

            # Find existing pickings that are not done or cancelled
            pickings = order.picking_ids.filtered(lambda x: x.state not in ('done', 'cancel'))

            # If there are no existing pickings, create a new one
            if not pickings:
                res = order._prepare_picking()
                picking = StockPicking.with_user(SUPERUSER_ID).create(res)
                pickings = picking
            else:
                picking = pickings[0]

            # Initialize an empty list to collect stock moves
            all_moves = self.env['stock.move']

            # Iterate over each order line
            for line in order.order_line:
                if line.delivery_schedule_ids:
                    # If the order line has delivery schedules, create pickings based on those schedules
                    for schedule in line.delivery_schedule_ids:
                        picking_vals = {
                            'partner_id': order.partner_id.id,
                            'picking_type_id': schedule.delivery_place.in_type_id.id,
                            'location_dest_id': schedule.delivery_place.lot_stock_id.id,
                            'location_id': order.partner_id.property_stock_supplier.id,
                            # 'state':'assigned',
                            'scheduled_date': schedule.date,
                            'origin': order.name,
                            'move_ids': [(0, 0, {
                                'product_id': line.product_id.id,
                                'name': line.name,
                                'product_uom_qty': schedule.quantity,
                                'product_uom': line.product_uom.id,
                                'date': schedule.date,
                                'location_id': order.partner_id.property_stock_supplier.id,
                                'location_dest_id': schedule.delivery_place.lot_stock_id.id,
                                'purchase_line_id': line.id,
                            })]
                        }
                        # Create a picking for each delivery schedule
                        created_picking = StockPicking.create(picking_vals)
                        created_picking.action_confirm()
                        # created_picking._action_assign()
                else:
                    # If no delivery schedules exist, create a regular stock move for the order line
                    moves = order.order_line._create_stock_moves(picking)
                    moves = moves.filtered(lambda x: x.state not in ('done', 'cancel'))._action_confirm()
                    all_moves |= moves  # Add these moves to the all_moves list

                    # Assign sequence numbers to stock moves
                    seq = 0
                    for move in sorted(moves, key=lambda move: move.date):
                        seq += 5
                        move.sequence = seq

                    # Assign moves to pickings
                    moves._action_assign()

            # Only call _get_impacted_pickings and confirm forward pickings if moves were created
            if all_moves:
                # Get forward pickings (created by push rules) and confirm them
                forward_pickings = self.env['stock.picking']._get_impacted_pickings(all_moves)
                (pickings | forward_pickings).action_confirm()
                # (pickings | forward_pickings)._action_assign()

                # Log the creation of the picking
                picking.message_post_with_source(
                    'mail.message_origin_link',
                    render_values={'self': picking, 'origin': order},
                    subtype_xmlid='mail.mt_note',
                )

        return True

    def action_copy_from_rfq(self):
        """
        This method will copy delivery schedules from the associated RFQ (Request for Quotation)
        to the Purchase Order's delivery schedule.
        """
        if not self.rfq_id:
            raise ValidationError(_('Please link at least one RFQ to this Purchase Order.'))

        # Clear existing delivery schedules if needed
        self.delivery_schedule_ids = [[6, 0, []]]

        # Loop through the linked RFQ
        for rfq in self.rfq_id:
            for line in self.order_line:
                rfq_schedules = line.lot_id.deliver_schedule_ids
                line.delivery_schedule_ids = [[0, 0, {
                    'purchase_id': self.id,
                    'purchase_order_line': line.id,
                    'product_id': schedule.product_id.id,
                    'assign_person': schedule.assign_person.id,
                    'quantity': schedule.delivery_qty,
                    'date': schedule.receive_date,
                    'delivery_place': schedule.delivery_place.id
                }] for schedule in rfq_schedules]
        return True

    # def _prepare_invoice(self):
    #     """Prepare the dict of values to create the new invoice for a purchase order."""
    #     self.ensure_one()
    #     move_type = self._context.get('default_move_type', 'in_invoice')
    #
    #     # Base invoice values
    #     invoice_vals = super(PurchaseOrder, self)._prepare_invoice()
    #
    #     # Add custom conversion rate if applicable
    #     if self.local_currency > 0 and self.currency_id != self.company_id.currency_id:
    #         invoice_vals['custom_conversion_rate'] = self.local_currency
    #
    #     return invoice_vals


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    rfq_line_ids = fields.Binary(compute='compute_rfq_lines')

    lot_id = fields.Many2one(
        'request.for.quotation.line', string='RFQ LOT', domain="""[('id', 'in', rfq_line_ids)]"""
    )
    rfq_id = fields.Many2one('request.for.quotation', string='Request for Quotation')
    requisition_id = fields.Many2one(
        comodel_name='brac.purchase.requisition',
        string='Purchase Requisition', related='requisition_line_id.requisition_id', store=True
    )
    requisition_line_id = fields.Many2one(comodel_name='brac.purchase.requisition.line', string='Requisition Lines')
    framework_agreement_id = fields.Many2one('framework.agreement', string='Framework Agreement')
    framework_agreement_line_id = fields.Many2one(
        comodel_name='framework.agreement.line', string='Framework Agreement Line'
    )
    delivery_schedule_ids = fields.One2many(
        comodel_name='purchase.delivery.schedule', inverse_name='purchase_order_line', string="Delivery Schedules"
    )
    selected_qty = fields.Float(
        string='Selected Quantity', compute='compute_delivery_schedule_qty', store=True
    )
    remaining_qty = fields.Float(string='Remaining Quantity', compute='_compute_remaining_qty', store=True)

    # foreign_currency = fields.Float(
    #     string='Unit Rate(Local)', default=0.0, compute='compute_foreign_currency', store=True, compute_sudo=True
    # )
    # # foreign_currency_id = fields.Many2one('res.currency', string='Foreign Currency')
    # foreign_price_subtotal = fields.Float(string='Subtotal(Local)', default=0.0, compute='compute_foreign_currency',
    #                                       compute_sudo=True, store=True)
    vat_and_ait = fields.Selection(
        [('including_vat_tax', 'Including VAT and Tax'),
         ('excluding_vat_tax', 'Excluding VAT and Tax'),
         ('vat_exclude_tax_include', 'VAT Exclude Tax Included'),
         ('vat_exempted_tax_include', 'VAT Exempted Tax Included'),
         ('vat_include_tax_exempted', 'VAT Included Tax Exempted')], default='vat_exclude_tax_include', string='VAT & TAX'
    )
    is_gift = fields.Boolean(string='Is Gift', default=False)

    @api.depends('product_qty', 'price_unit', 'taxes_id')
    def _compute_amount(self):
        """Override to make gift items have zero amount"""
        for line in self:
            if line.is_gift:
                line.update({
                    'price_subtotal': 0.0,
                    'price_total': 0.0,
                    'price_tax': 0.0,
                })
            else:
                super(PurchaseOrderLine, line)._compute_amount()

    @api.onchange('product_id')
    def onchange_product_id(self):
        """Automatically set price to 0 for gift products and prevent price changes"""
        result = super(PurchaseOrderLine, self).onchange_product_id()
        if self.product_id and self.product_id.is_gift:
            self.price_unit = 0.0
            self.is_gift = True
        return result

    @api.onchange('price_unit')
    def onchange_price_unit(self):
        """Prevent changing price for gift items"""
        if self.is_gift and self.price_unit != 0:
            raise UserError(_("You cannot change the price of a gift item. Price must remain 0."))
            self.price_unit = 0.0

    # @api.model
    # def create(self, vals):
    #     """Ensure gift items have zero price when created"""
    #     if vals.get('product_id'):
    #         product = self.env['product.product'].browse(vals['product_id'])
    #         if product.is_gift:
    #             vals.update({
    #                 'price_unit': 0.0,
    #                 'is_gift': True,
    #             })
    #     return super(PurchaseOrderLine, self).create(vals)

    def write(self, vals):
        """Prevent price changes for gift items"""
        if 'price_unit' in vals:
            for line in self:
                if line.is_gift and vals['price_unit'] != 0:
                    raise UserError(_("You cannot change the price of a gift item. Price must remain 0."))
        return super(PurchaseOrderLine, self).write(vals)

    @api.constrains("vat_and_ait", "taxes_id")
    def _check_vat_and_ait_tax(self):
        for line in self:
            if line.vat_and_ait == "excluding_vat_tax" and not line.taxes_id:
                raise ValidationError(_(
                    "VAT & TAX is set to 'Excluded' for product '%s', "
                    "but no taxes are set. Please add taxes."
                ) % (line.product_id.display_name or "Unnamed Product"))

    # @api.depends('price_unit', 'order_id.currency_id', 'order_id.purchase_process', 'order_id.local_currency',
    #              'product_qty')
    # def compute_foreign_currency(self):
    #     for line in self:
    #         if line.order_id.purchase_process == 'foreign_purchase':
    #             line.foreign_currency = line.price_unit * line.order_id.local_currency
    #             line.foreign_price_subtotal = line.foreign_currency * line.product_qty
    #         else:
    #             line.foreign_currency = line.price_unit * line.order_id.local_currency
    #             line.foreign_price_subtotal = 0

    @api.onchange('price_unit')
    def _compute_price_unit(self):
        for rec in self:
            if rec.order_id.purchase_process == 'local_purchase':
                continue
            rec.foreign_currency = rec.order_id.local_currency * rec.price_unit

    @api.onchange('framework_agreement_line_id', 'product_id')
    def _onchange_fw_line_id(self):
        for rec in self:
            if fa_line := rec.framework_agreement_line_id:
                rec.price_unit = fa_line.foreign_price_unit if fa_line.fp_id.has_foreign else fa_line.price_unit

    @api.onchange('product_id')
    def onchange_product_id(self):
        super(PurchaseOrderLine, self).onchange_product_id()
        self._onchange_fw_line_id()

    @api.depends('product_qty', 'product_uom', 'company_id', 'framework_agreement_line_id')
    def _compute_price_unit_and_date_planned_and_name(self):
        super()._compute_price_unit_and_date_planned_and_name()
        self._onchange_fw_line_id()

    @api.depends('delivery_schedule_ids.quantity')
    def compute_delivery_schedule_qty(self):
        for rec in self:
            rec.selected_qty = sum(line.quantity for line in rec.delivery_schedule_ids)

    @api.depends('product_qty', 'selected_qty')
    def _compute_remaining_qty(self):
        for line in self:
            line.remaining_qty = line.product_qty - line.selected_qty

    # based on the main steream we need to rework regarding this ***********************************************

    def write(self, vals):
        """Override the write method to add validation."""
        res = super(PurchaseOrder, self).write(vals)
        self._check_requisition_amount()  # Check award status before saving
        return res

    def _check_requisition_amount(self):
        for rec in self:
            if not rec.requisition_line_id and rec.quotation_line_id:
                continue

            po_unit_price = rec.price_unit
            req_unit_price = rec.requisition_line_id.price_unit
            if not (po_unit_price and req_unit_price):
                continue
            # compare po_unit_price and req_unit_price if po_unit_price > req_unit_price
            compare_value = float_compare(po_unit_price, req_unit_price, precision_digits=2)
            # if rec.requisition_line_id and utils.compare_po_and_req_unit_price(po_unit_price, req_unit_price):
            if compare_value == 1:
                raise ValidationError(_(
                    'Po Unit price can not be bigger than Requisition unit price. Reference: {}'.format(
                        rec.product_id.display_name))
                )

    @api.constrains('framework_agreement_line_id', 'price_unit', 'product_qty', 'price_subtotal')
    def _check_qo_amount(self):
        for rec in self:
            if not rec.framework_agreement_line_id:
                continue
            if rec.price_unit != rec.framework_agreement_line_id.price_unit:
                raise ValidationError(_(
                    'Po Unit price can not be different from the Agreement unit price. Reference: {}'.format(
                        rec.product_id.display_name)
                ))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('product_id'):
                product = self.env['product.product'].browse(vals['product_id'])
                if product.is_gift:
                    vals.update({
                        'price_unit': 0.0,
                        'is_gift': True,
                    })
            self._check_po_quantity()
        return super().create(vals_list)

    # @api.constrains('product_qty', 'requisition_line_id', 'state')
    def _check_po_quantity(self):
        """
        Constraint to ensure that the total ordered quantity does not exceed the requisition quantity.
        """
        for po_line in self:
            # Only validate if requisition line is linked
            if not po_line.requisition_line_id and po_line.quotation_line_id:
                continue

            if po_line.product_uom != po_line.requisition_line_id.uom_id:
                raise ValidationError(
                    _('The Unit of Measure (UOM) for product %s in the purchase order line '
                      'must be the same as the UOM in the requisition line.')
                    % po_line.product_id.display_name
                )
            # Recompute the total quantity for the requisition line
            requisition_qty = po_line.requisition_line_id.product_uom_qty or 0.0
            remaining_qty = requisition_qty - po_line.requisition_line_id.po_quantity or 0.0

            # Recompute the total quantity for the requisition line
            # total_ordered_qty = sum(
            #     line.product_qty for line in po_line.requisition_line_id.purchase_order_line_ids
            #     if line.state != 'cancel'
            # )

            # if total_ordered_qty > requisition_qty:
            #     raise ValidationError(
            #         _('The total quantity ordered for product %s exceeds the requisition quantity.')
            #         % po_line.product_id.display_name
            #     )

            # Check if the total ordered quantity exceeds the requisition quantity
            if remaining_qty < po_line.product_qty:
                raise ValidationError(
                    _('The total quantity ordered for product %s exceeds the requisition quantity.')
                    % po_line.product_id.display_name
                )

    @api.depends('order_id.rfq_id')
    def compute_rfq_lines(self):
        for rec in self:
            rec.rfq_line_ids = list(
                set(rec.order_id.rfq_id.line_ids.mapped('id')) -
                set(rec.order_id.order_line.filtered(lambda line: line.id != rec.id).mapped('lot_id.id'))
            )

    @api.onchange('lot_id')
    def onchange_lot_id(self):
        """
        Onchange method to update fields based on selected Lot/Serial.
        """
        for line in self:
            if line.lot_id:
                line.product_id = line.lot_id.product_id.id
                line.product_qty = line.lot_id.product_uom_qty
                line.product_uom = line.lot_id.uom_id.id
                # line.price_unit = line.lot_id.price_unit
                # line.price_subtotal = line.lot_id.subtotal
                line.name = line.lot_id.specification
                line.requisition_id = line.lot_id.requisition_id.id
                line.requisition_line_id = line.lot_id.requisition_line_id.id

    @api.onchange('product_id')
    def onchange_product_id(self):
        super(PurchaseOrderLine, self).onchange_product_id()
        self.onchange_lot_id()

    def write(self, vals):
        for line in self:
            # self._check_po_quantity()
            # Check if the price unit is being changed
            if 'price_unit' in vals and line.price_unit != vals['price_unit']:
                # Create a record in the price history table
                self.env['purchase.order.line.price.history'].create({
                    'po_id': line.order_id.id,  # Linking to purchase order
                    'purchase_order_line_id': line.id,
                    'product_id': line.product_id.id,
                    'old_price': line.price_unit,
                    'new_price': vals['price_unit'],
                    'change_date': fields.Datetime.now(),
                    'user_id': self.env.user.id,
                })

        # Call the super method to continue the write process
        return super(PurchaseOrderLine, self).write(vals)

    def delivery_schedule_wizard(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Delivery Schedule'),
            'res_model': 'purchase.delivery.schedule.wizard',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                # 'default_order_id':self.purchase_id,
                'default_purchase_id': self.order_id.id,
                'default_order_line': self.id,
                'default_product_id': self.product_id.id,  # Adjust if needed
                # 'default_uom_id': self.uom_id.id,
                'default_quantity': self.remaining_qty,  # Adjust if needed
            },
        }

    @api.constrains('product_qty', 'framework_agreement_line_id')
    def check_po_qty_fw(self):
        for rec in self:
            if not rec.framework_agreement_line_id:
                continue
            framework_agreement_line_qty = rec.framework_agreement_line_id.product_uom_qty
            framework_total_po_qty = rec.framework_agreement_line_id.total_po_qty
            if framework_total_po_qty > framework_agreement_line_qty:
                raise ValidationError(_('Quantity exceeding the framework agreement qty'))


class PurchaseOrderApproval(models.Model):
    _name = 'po.approval.history'
    _rec_name = 'po_id'
    _description = 'Approval History'

    date = fields.Datetime('Date', default=fields.Datetime.now)
    stage_id = fields.Many2one('approval.line', string='Approval Stage')
    user_id = fields.Many2one('res.users', 'Action Taken By', default=lambda self: self.env.user)
    action_type = fields.Selection(
        [
            ('authorized', 'Authorized'),
            ('sent_back', 'Sent Back'),
            ('review', 'Review')
        ],
        required=True
    )
    po_id = fields.Many2one(
        comodel_name='purchase.order',
        string="Purchase Order",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False)
    note = fields.Text('Note', translate=True)


class ApprovalLine(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(selection_add=[('po', 'PO')], ondelete={'po': 'set default'})


class PurchaseOrderLinePriceHistory(models.Model):
    _name = 'purchase.order.line.price.history'
    _rec_name = 'po_id'
    _description = 'Purchase Order Line Price History'

    po_id = fields.Many2one('purchase.order', string='Purchase Order', required=True)
    purchase_order_line_id = fields.Many2one('purchase.order.line', string='Purchase Order Line', required=True)
    product_id = fields.Many2one('product.product', string='Product', required=True)
    old_price = fields.Float(string='Old Price', required=True)
    new_price = fields.Float(string='New Price', required=True)
    change_date = fields.Datetime(string='Change Date', default=fields.Datetime.now)
    user_id = fields.Many2one('res.users', string='Changed By', default=lambda self: self.env.user)


class PurchaseDeliverySchedule(models.Model):
    _name = 'purchase.delivery.schedule'
    _description = 'Delivery Schedule for Purchase Order Line'

    purchase_id = fields.Many2one(comodel_name='purchase.order', string="Purchase Order", required=False, index=True,
                                  copy=False)
    purchase_order_line = fields.Many2one(comodel_name='purchase.order.line', string='Purchase Order Line',
                                          required=True)
    # rfq_line_id = fields.Many2one('request.for.quotation.line', string='Request For Quotation Line')
    product_id = fields.Many2one('product.product', string='Product', ondelete='restrict')
    assign_person = fields.Many2one('hr.employee', string='Assigned Person', required=False, ondelete='restrict')
    outside_person = fields.Text(string='Assigned Person Outside', tracking=True)
    quantity = fields.Float('Delivery Quantity', required=True)
    date = fields.Date('Receive Date', required=True)
    # quantity = fields.Float('Delivery Quantity', required=True)
    # order_line_id = fields.Many2one('purchase.order.line', string="Purchase Order Line")
    delivery_place = fields.Many2one('stock.warehouse', string='Delivery Location', auto_join=True)
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', store=True)

    @api.constrains('product_id', 'quantity')
    def _check_product_and_qty(self):
        for schedule in self:
            order_line = self.env['purchase.order.line'].search([
                ('order_id', '=', schedule.purchase_id.id),
                ('product_id', '=', schedule.product_id.id)
            ], limit=1)
            if not order_line:
                raise ValidationError(_('The product %s is not listed in the RFQ lines.') % schedule.product_id.name)
            if schedule.quantity > order_line.product_qty:
                raise ValidationError(_(
                    'The delivery quantity (%s) for product %s exceeds the available quantity (%s) in the RFQ line.'
                ) % (schedule.quantity, schedule.product_id.name, order_line.product_qty))

    def delivery_schedule_time_extension_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Delivery Time Extension'),
            'res_model': 'po.delivery.schedule.wizard',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_purchase_id': self.purchase_id.id,
                'default_delivery_schedule_id': self.id,
                'default_po_line_id': self.purchase_order_line.id,
                'default_po_receive_date': self.date,
            },
        }


# class CurrencyRateInherited(models.Model):
#     _inherit = 'res.currency'
#
#     def _convert(self, from_amount, to_currency, company=None, date=None,
#                  round=True):  # noqa: A002 builtin-argument-shadowing
#         res = super()._convert(from_amount, to_currency, company=company, date=date, round=round)
#
#         if self.env.context.get('active_model', None) == 'purchase.order':
#             po = self.env['purchase.order'].browse(self.env.context.get('active_id', None))
#
#             if from_amount:
#                 if to_currency.id == po.company_id.currency_id.id:
#                     to_amount = from_amount * po.local_currency
#
#                     res = to_currency.round(to_amount) if round else to_amount
#             else:
#                 return 0.0
#         return res


# class AccountPaymentRegisterInherit(models.TransientModel):
#     _inherit = 'account.payment.register'
#
#     custom_conversion_rate = fields.Float(string="Conversion Rate", default=1.0)
#
#     @api.model
#     def default_get(self, fields):
#         res = super(AccountPaymentRegisterInherit, self).default_get(fields)
#         if 'line_ids' in res:
#             # Fetch the account move from the context using `line_ids`
#             lines = self.env['account.move.line'].browse(res['line_ids'][0][2])
#             moves = lines.mapped('move_id')
#             in_invoice_move = moves.filtered(lambda m: m.move_type == 'in_invoice')
#             if in_invoice_move and in_invoice_move.custom_conversion_rate:
#                 res['custom_conversion_rate'] = in_invoice_move.custom_conversion_rate
#         return res
#
#     def _create_payments(self):
#         """
#         Override to pass the custom_conversion_rate to account.payment.
#         """
#         payments = super(AccountPaymentRegisterInherit, self)._create_payments()
#
#         # Update the custom_currency_rate on payments
#         for payment in payments:
#             if self.custom_conversion_rate and self.custom_conversion_rate != 1.0:
#                 payment.custom_currency_rate = self.custom_conversion_rate
#
#         return payments
#
#     def _apply_custom_conversion_rate(self, payment_vals):
#         """
#         Adjust payment values based on custom conversion rate for foreign currency transactions.
#         """
#         self.ensure_one()
#
#         # Get the adjusted amount using the custom conversion rate
#         adjusted_amount = self.source_amount_currency * self.custom_conversion_rate
#
#         # Update the payment values
#         payment_vals.update({
#             'amount': adjusted_amount,
#             'custom_conversion_rate': self.custom_conversion_rate,
#         })
#
#         # Create a journal entry to account for the currency adjustment
#         self._create_conversion_rate_journal_entry(adjusted_amount, payment_vals)
#
#     def _create_payment_vals_from_wizard(self, batch_result):
#         """
#         Override the method to include custom_conversion_rate in the payment values.
#         """
#         payment_vals = super(AccountPaymentRegisterInherit, self)._create_payment_vals_from_wizard(batch_result)
#
#         # Apply custom conversion rate if set
#         if self.custom_conversion_rate != 0 and self.currency_id != self.company_currency_id:
#             # Adjust the amount using the custom conversion rate
#             # adjusted_amount = self.amount * self.custom_conversion_rate
#
#             # Update the payment values with the adjusted amount and custom conversion rate
#             payment_vals.update({
#                 # 'amount': adjusted_amount,
#                 'custom_currency_rate': self.custom_conversion_rate,
#             })
#         return payment_vals
#
#
# class AccountPaymentInherit(models.Model):
#     _inherit = 'account.payment'
#
#     custom_currency_rate = fields.Float(string="Custom Conversion Rate", default=1.0)
#
#     def _prepare_move_line_default_vals(self, write_off_line_vals=None, force_balance=None):
#         """
#         Override the method to apply custom logic after calling the super method.
#         """
#         self.ensure_one()
#
#         # Call the super method
#         line_vals_list = super(AccountPaymentInherit, self)._prepare_move_line_default_vals(write_off_line_vals,
#                                                                                             force_balance)
#         account_move_line_id = self.env.context.get('active_id', )
#         active_model = self.env.context.get('active_model')
#         if active_model == 'account.move.line' and not self.env.context.get('default_is_loan'):
#             if not account_move_line_id:
#                 return line_vals_list
#
#             account_move_obj = self.env['account.move'].browse(account_move_line_id)
#             # account_move = account_move_line_obj
#
#             for line_vals in line_vals_list:
#                 if account_move_obj.move_type == 'in_invoice' and account_move_obj.line_ids.purchase_line_id.order_id.purchase_process == 'foreign_purchase':
#
#                     if account_move_obj.custom_conversion_rate != 1.0 and self.currency_id != self.company_id.currency_id:
#                         if (abs(line_vals['amount_currency']) not in [0.0, line_vals['debit']] and abs(
#                                 line_vals['amount_currency']) not in [0.0, line_vals['credit']]):
#                             if line_vals['debit'] > 0.0:
#                                 line_vals['debit'] = abs(
#                                     line_vals['amount_currency']) * account_move_obj.custom_conversion_rate
#                             if line_vals['credit'] > 0.0:
#                                 line_vals['credit'] = abs(
#                                     line_vals['amount_currency']) * account_move_obj.custom_conversion_rate
#                         else:
#                             line_vals[
#                                 'debit'] *= account_move_obj.custom_conversion_rate  # line_vals['debit'] = line_vals['debit']*account_move_obj.custom_conversion_rate
#                             line_vals['credit'] *= account_move_obj.custom_conversion_rate
#
#         return line_vals_list
