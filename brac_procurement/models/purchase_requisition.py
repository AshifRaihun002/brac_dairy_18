from itertools import product
from urllib import parse
from datetime import datetime, timedelta
from markupsafe import Markup

from odoo.http import request
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError


class PurchaseRequisitionLine(models.Model):
    _name = 'brac.purchase.requisition.line'
    _description = 'Purchase Requisition Line'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    requisition_id = fields.Many2one(
        comodel_name='brac.purchase.requisition',
        string="Order Reference",
        required=True,
        ondelete='restrict',
        index=True,
        copy=False
    )
    is_processed = fields.Boolean(
        string="Processed",
        default=False
    )
    serial_no = fields.Char(string='SR No', readonly=False, copy=False)

    selected = fields.Boolean(
        string='Selected'
    )
    product_id = fields.Many2one(
        comodel_name='product.product',
        string='Product',
        required=True,
        ondelete='restrict'
    )
    specification = fields.Text(
        string='Specification', required=True
    )
    stage_id = fields.Many2one(
        "approval.line",
        "Approval Stage",
        related="requisition_id.stage_id",
        copy=False,
        tracking=True,
    )
    product_cat_id = fields.Many2one(
        'product.category',
        string='Product Category',
        compute='_product_cat_get',
        copy=False,
        tracking=True
    )
    product_uom_qty = fields.Float(
        string='Quantity',
        default=1,
        required=True
    )
    process_id = fields.Many2one('procurement.process')

    pro_state = fields.Boolean(string="Process", default=False, copy=False)

    selected_qty = fields.Float(
        string='Selected Quantity',
        compute='compute_delivery_schedule_qty',
        store=True
    )
    remaining_qty = fields.Float(
        string='Remaining Quantity',
        compute='_compute_remaining_qty',
        store=True
    )
    price_unit = fields.Float(
        string='Unit Price',
        compute='_compute_price_unit',
        store=True
    )
    uom_category_id = fields.Many2one(
        comodel_name='uom.category',
        string='UoM Category',
        related='product_id.uom_id.category_id',
        store=True,
        readonly=True
    )

    uom_id = fields.Many2one(
        comodel_name='uom.uom',
        string='Unit of Measure',
        required=True,  # Only show UoMs under the product's UoM category
    )
    responsible_person = fields.Many2one(
        "hr.employee",
        string="Responsible Person"
    )
    last_po_id = fields.Many2one(
        'purchase.order',
        string="Last Purchase Order",
        compute="_compute_last_po_data",
        store=True,
        readonly=True
    )

    last_po_line_id = fields.Many2one(
        'purchase.order.line',
        string="Last Purchase Order Line",
        compute="_compute_last_po_data",
        store=True,
        readonly=False
    )
    last_po_vendor = fields.Many2one('res.partner', string="Last Po Vendor", related="last_po_id.partner_id",
                                     store=True)
    last_po_qty = fields.Float(string="Last PO QTY",
                               related="last_po_line_id.product_qty",
                               store=True,
                               readonly=False)

    last_price_unit = fields.Float(
        string="Last PO Price",
        related="last_po_line_id.price_unit",
        store=True,
        readonly=False
    )
    lead_time = fields.Integer(string="Lead Time (Days)")

    @api.depends('last_price_unit')
    def _compute_price_unit(self):
        for rec in self:
            if rec.last_price_unit and rec.last_price_unit > 0:
                rec.price_unit = rec.last_price_unit
            else:
                rec.price_unit = rec.price_unit

    subtotal = fields.Float(
        string='Approximate Cost',
        compute='_compute_subtotal',
        store=True
    )

    remarks = fields.Text(
        string='Remarks',
        translate=True
    )
    state = fields.Selection([
        ('draft', "Draft"),
        ('approval_pending', "Approval Pending"),
        ('done', "Approved"),
        ('sent_back', 'Sent Back'),
        ('cancel', "cancel"),
    ], default='draft', string="State", tracking=True, required=True, readonly=True
    )
    deliver_schedule_ids = fields.One2many(
        comodel_name='purchase.requisition.delivery.schedule',
        inverse_name='requisition_line'
    )
    purchase_order_line_ids = fields.One2many(
        comodel_name='purchase.order.line',
        inverse_name='requisition_line_id',
        string='Purchase Order Line'
    )
    po_rec_qty = fields.Float(
        string='PO Received Qty',
        compute='compute_po_line_product_qty',
        store=True
    )
    rfq_line_ids = fields.One2many(
        comodel_name='request.for.quotation.line',
        inverse_name='requisition_line_id',
        string='RFQ Line'
    )
    rfq_product_qty = fields.Float(
        string='RFQ Product Qty', default=0.0
    )
    rfq_selected_qty = fields.Float(
        string='RFQ Select Qty',
        compute='compute_rfq_product_qty',
        store=True
    )

    po_quantity = fields.Float(
        string='Ordered Quantity',
        compute='_compute_total_po_quantity',
        store=True,
    )
    procurement_process_line_ids = fields.One2many(
        'procurement.process.line',
        'requisition_line_id',
        string='Procurement Process Lines'
    )
    stock_qty = fields.Float(string='Current Stock', compute='get_stock_qty', store=True)
    prod_current_stock = fields.Float(string="Present Stock", related="product_id.qty_available", store=True)

    company_id = fields.Many2one(
        'res.company',
        string="Company",
        compute='_compute_company_id',
        # inverse='_inverse_company_id',
        store=True
    )
    concern_dept = fields.Many2one(
        related='requisition_id.concern_dept',
        store=True,
        readonly=False
    )
    requesting_dept = fields.Many2one(
        related='requisition_id.requesting_dept',
        store=True,
        readonly=False
    )
    purchase_type = fields.Selection(
        related='requisition_id.purchase_type',
        store=True,
        readonly=False
    )
    last_line_serial = fields.Integer(string="Last Line Serial", default=0)

    product_domain_ids = fields.Binary(compute='_compute_product_domain_ids')
    total_procure_qty = fields.Float(string='Procure Quantity', compute='compute_total_procure_qty', store=False)
    procurement_status = fields.Selection(
        selection=[
            ('pending', 'Pending'),
            ('partial', 'Partially Processed'),
            ('full', 'Fully Processed')
        ],
        string='Procurement Status',
        compute='_compute_procurement_status',
        store=True,
        tracking=True
    )

    @api.depends('product_uom_qty', 'total_procure_qty')
    def _compute_procurement_status(self):
        for rec in self:
            if rec.total_procure_qty == 0:
                rec.procurement_status = 'pending'
            elif rec.total_procure_qty >= rec.product_uom_qty:
                rec.procurement_status = 'full'
            else:
                rec.procurement_status = 'partial'

    @api.depends('procurement_process_line_ids.product_uom_qty', 'procurement_process_line_ids.pp_id.state')
    def compute_total_procure_qty(self):
        for rec in self:
            rec.total_procure_qty = sum(
                line.product_uom_qty for line in rec.procurement_process_line_ids if line.pp_id.state != 'cancel' and line.pp_id.state == 'confirm')

    @api.depends('product_cat_id', 'requisition_id.store_type')
    def _compute_product_domain_ids(self):
        for rec in self:
            if rec.requisition_id.store_type and rec.product_cat_id:
                rec.product_domain_ids = self.env['product.product'].search(
                    [('store_type', '=', rec.requisition_id.store_type),
                     ('categ_id', '=', rec.product_cat_id.id)]).ids
            else:
                rec.product_domain_ids = self.env['product.product'].search(
                    [('store_type', '=', rec.requisition_id.store_type)]).ids

    @api.depends('product_id')
    def _product_cat_get(self):
        for line in self:
            line.product_cat_id = line.product_id.categ_id.id if line.product_id else False

    @api.constrains('product_id', 'order_id')
    def _check_product_category(self):
        """Also enforce on save (for imports, etc.)."""
        for line in self:
            if line.requisition_id.product_cat_id and line.product_id.categ_id != line.requisition_id.product_cat_id:
                raise ValidationError(
                    f"Product '{line.product_id.display_name}' must belong to "
                    f"category '{line.requisition_id.product_cat_id.display_name}'."
                )

    @api.depends('product_id')
    def _compute_last_po_data(self):
        """
        Get the last approved PO line for the product
        based on purchase.order.date_approve.
        """
        for rec in self:
            if not rec.product_id:
                rec.last_po_id = False
                rec.last_po_line_id = False
                rec.last_price_unit = 0.0
                continue

            # Search PO lines by product
            po_lines = self.env['purchase.order.line'].search(
                [
                    ('product_id', '=', rec.product_id.id),
                    ('order_id.state', 'in', ['purchase', 'done']),
                    ('order_id.date_approve', '!=', False),
                ],
                limit=1,
                order='id desc'  # fallback ordering
            )

            # Sort them in Python by order_id.date_approve
            last_po_line = sorted(
                po_lines,
                key=lambda l: l.order_id.date_approve or fields.Datetime.from_string("1970-01-01"),
                reverse=True
            )[:1]

            last_po_line = last_po_line[0] if last_po_line else False

            if last_po_line:
                rec.last_po_id = last_po_line.order_id.id
                rec.last_po_line_id = last_po_line.id
                rec.last_price_unit = last_po_line.price_unit
            else:
                rec.last_po_id = False
                rec.last_po_line_id = False
                rec.last_price_unit = 0.0

    @api.depends('requisition_id.company_id')
    def _compute_company_id(self):
        for line in self:
            if line.requisition_id:
                line.company_id = line.requisition_id.company_id
            else:
                line.company_id = False

    @api.depends('product_id', 'product_uom_qty')
    def get_stock_qty(self):
        """Get Product and Warehouse-wise stock on hand and store on lines"""
        for rec in self:
            rec.stock_qty = 0.0  # default
            if not (rec.product_id and rec.requisition_id.concern_dept.location_id):
                continue

            location = rec.requisition_id.concern_dept.location_id

            stock_quant = self.env['stock.quant'].sudo().search([
                ('location_id', '=', location.id),
                ('product_id', '=', rec.product_id.id)
            ], limit=1)

            rec.stock_qty = stock_quant.quantity if stock_quant else 0.0

    def unlink(self):
        for record in self:
            if record.requisition_id.state != 'draft':
                raise UserError(_("You cannot delete a record that is not in draft state."))
        return super(PurchaseRequisitionLine, self).unlink()

    def generate_procurement_process_line(self):
        # Use sudo() to bypass access rights temporarily
        self_sudo = self.sudo()

        # Check that all selected requisition lines belong to requisitions in "done" state
        if any(line.requisition_id.state != 'done' for line in self_sudo):
            raise ValidationError(
                _('You cannot create a Procurement Process for requisition lines that are not in a "Done" state requisition.')
            )

        # Check remaining quantity and filter lines with available quantity
        lines_with_quantity = self_sudo.filtered(
            lambda line: (line.product_uom_qty - line.total_procure_qty) > 0
        )

        if not lines_with_quantity:
            raise ValidationError(
                _('There are no requisition lines with remaining quantity to procure. All quantities have already been processed.')
            )

        # Check if any of these lines already have non-canceled procurement processes
        existing_process_lines = self_sudo.env['procurement.process.line'].search([
            ('requisition_line_id', 'in', lines_with_quantity.ids),
            ('pp_id.state', '!=', 'cancel')
        ])

        if existing_process_lines:
            raise ValidationError(
                _('Some requisition lines already have active Procurement Processes. You cannot create new ones.')
            )

        # Reference to the form view for the procurement process
        res = self_sudo.env.ref('brac_procurement.view_procurement_process_form')

        # Collect remarks from all requisition lines and filter out False or None values
        valid_remarks = filter(None, lines_with_quantity.mapped('remarks'))
        concatenated_remarks = ', '.join(valid_remarks)

        # Get unique requisition IDs
        requisition_ids = lines_with_quantity.mapped('requisition_id').ids

        # Prepare requisition line data with remaining quantities
        requisition_line_data = []
        for line in lines_with_quantity:
            remaining_qty = line.product_uom_qty - line.total_procure_qty
            requisition_line_data.append((0, 0, {
                'requisition_line_id': line.id,
                'product_uom_qty': remaining_qty,
                'product_id': line.product_id.id,
                'price_unit': line.price_unit,
                'selected': False,
                'specification': line.specification,
                'uom_id': line.uom_id.id,
                'subtotal': line.price_unit * remaining_qty,
                'is_processed': False,
                'remarks': line.remarks,
            }))

        # Get the company ID from the first record
        company_id = lines_with_quantity[0].company_id.id if lines_with_quantity else False

        # Prepare the result dictionary
        result = {
            'name': _('Procurement Process'),
            'view_type': 'form',
            'view_mode': 'form',
            'view_id': res.id if res else False,
            'res_model': 'procurement.process',
            'type': 'ir.actions.act_window',
            'target': 'current',
            'context': {
                'default_company_id': company_id,
                'default_requisition_ids': [(6, 0, requisition_ids)],
                'default_requisition_item_ids': [(6, 0, lines_with_quantity.ids)],
                'default_requisition_line_ids': requisition_line_data,
                'default_remarks': concatenated_remarks,
                'skip_onchange': True,  # Prevent onchange conflicts
            },
        }

        return result

    @api.model_create_multi
    def create(self, vals_list):
        result = super(PurchaseRequisitionLine, self).create(vals_list)
        for vals in vals_list:
            create_note = ''
            if vals.get('product_id'):
                product_name = self.env['product.product'].browse(vals['product_id']).name
                create_note = u'\u2022' + " Product Added. Name: {}, Requesting Qty: {}, Unit Price: {} ".format(
                    product_name, str(vals.get('product_uom_qty', 0)), str(vals.get('price_unit', 0))
                )
            if len(create_note) > 0:
                result.requisition_id.message_post(body=create_note)
            result._generate_serial_number()
        return result

    def write(self, vals):

        if 'price_unit' in vals:
            # Check if the new price is <= 0
            if vals['price_unit'] <= 0:
                for rec in self:
                    product_name = rec.product_id.display_name or 'Unknown Product'
                    raise ValidationError(
                        _('Unit Price must be greater than 0. Product: %s') % product_name
                    )
        tracking_notes = []
        if vals.get('product_uom_qty'):
            qty_notes = "\t\t" + u'\u2022' + " Requested Quantity Updated for Product {}".format(
                self.product_id.display_name) + "\n" + str(self.product_uom_qty) + u'\u2192' + str(
                vals['product_uom_qty'])
            tracking_notes += [qty_notes]
        if vals.get('product_id'):
            product_change_notes = "\t\t" + u'\u2022' + " Product Changed" + "\n" + str(
                self.product_id.name) + u'\u2192' + self.env['product.product'].browse(vals['product_id']).name
            tracking_notes += [product_change_notes]

        if vals.get('price_unit'):
            qty_notes = "\t\t" + u'\u2022' + " Price Unit Updated for Product {}".format(
                self.product_id.display_name) + "\n" + str(self.price_unit) + u'\u2192' + str(
                vals['price_unit'])
            tracking_notes += [qty_notes]

        result = super(PurchaseRequisitionLine, self).write(vals)
        for note in tracking_notes:
            self.requisition_id.message_post(body=note)

        for rec in self:
            if not rec.serial_no:
                rec._generate_serial_number()


        return result

    def _generate_serial_number(self):
        """Generate unique serial numbers safely even if lines are deleted."""
        for rec in self:
            requisition = rec.requisition_id
            if not requisition or requisition.name in ('/', False):
                continue

            # Only assign serial if not already assigned
            if not rec.serial_no:
                # Increment the counter stored in requisition
                requisition.last_line_serial += 1
                rec.serial_no = f"{requisition.name}-{requisition.last_line_serial:02d}"

    @api.depends('purchase_order_line_ids.product_qty', 'purchase_order_line_ids.state')
    def _compute_total_po_quantity(self):
        """
        Compute the total quantity ordered for this requisition line.
        """
        for line in self:
            total_qty = sum(
                order_line.product_qty for order_line in line.purchase_order_line_ids if
                order_line.state != 'cancel' and order_line.product_id.id == line.product_id.id)
            line.po_quantity = total_qty

    # @api.constrains('price_unit')
    # def _check_price_unit(self):
    #     for rec in self:
    #         if rec.price_unit <= 0:
    #             raise ValidationError(_('Unit Price must be greater than 0. product: {}'.format(rec.product_id.name)))

    @api.depends('rfq_line_ids.selected_qty')
    def compute_rfq_product_qty(self):
        for rec in self:
            rec.rfq_selected_qty = sum(
                line.selected_qty for line in rec.rfq_line_ids if line.product_id.id == rec.product_id.id
            )
            rec.rfq_product_qty = sum(
                line.product_uom_qty for line in rec.rfq_line_ids if line.product_id.id == rec.product_id.id
            )

    @api.constrains('product_id', 'requisition_id')
    def _check_duplicate_product(self):
        for line in self:
            # Find other lines in the same requisition with the same product
            duplicate_lines = self.search([
                ('requisition_id', '=', line.requisition_id.id),
                ('product_id', '=', line.product_id.id),
                ('id', '!=', line.id)
            ])
            if duplicate_lines:
                # If duplicate exists, sum the quantities
                first_line = duplicate_lines[0]
                first_line.product_uom_qty += line.product_uom_qty
                # Remove the current line as it's now merged with the first line
                raise ValidationError(
                    _("Duplicate product detected. Quantity has been merged with an existing line.")
                )

    @api.onchange('product_id')
    def _onchange_product_id(self):
        """Update the UoM field based on the selected product."""
        for record in self:
            if record.product_id:
                record.uom_id = record.product_id.uom_id.id  # Set UoM to the product's UoM
                record.uom_category_id = record.product_id.uom_id.category_id  # Update UoM category
                record.specification = record.product_id.description_purchase
            else:
                record.uom_id = False
                record.uom_category_id = False
                record.specification = False

    @api.depends('purchase_order_line_ids.qty_received', 'purchase_order_line_ids.product_qty')
    def compute_po_line_product_qty(self):
        for rec in self:
            rec.po_rec_qty = sum(
                line.qty_received for line in rec.purchase_order_line_ids if line.product_id.id == rec.product_id.id
            )

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"Record - {rec.id}"

    @api.depends('product_uom_qty', 'selected_qty')
    def _compute_remaining_qty(self):
        for line in self:
            line.remaining_qty = line.product_uom_qty - line.selected_qty

    @api.depends('deliver_schedule_ids.delivery_qty')
    def compute_delivery_schedule_qty(self):
        for rec in self:
            rec.selected_qty = sum(line.delivery_qty for line in rec.deliver_schedule_ids)

    @api.depends('product_uom_qty', 'price_unit')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.product_uom_qty * line.price_unit

    # @api.depends('product_id')
    # def _compute_price_unit(self):
    #     for line in self:
    #         if line.product_id:
    #             line.price_unit = line.product_id.standard_price
    #         else:
    #             line.price_unit = line.price_unit

    @api.depends('product_id')
    def _compute_uom_id(self):
        for line in self:
            if line.product_id:
                line.uom_id = line.product_id.uom_id.id
            else:
                line.uom_id = False

    def action_generate_pp(self):
        for requisition_line in self:

            self.env.ref('brac_procurement.seq_lot_number').write({
                'prefix': 'LOT-',
                'padding': 3,
                'number_next': 1,
                'number_increment': 1,
            })

            # Generate the lot number using the sequence
            lot_number = self.env['ir.sequence'].next_by_code('lot.number.sequence')
            if not lot_number:
                raise ValidationError("Sequence for Lot Number not found.")

            # Filter selected lines
            selected_lines = requisition_line.filtered(lambda l: l.selected)

            if not selected_lines:
                raise ValidationError("No lines selected in the purchase requisition.")
            for line in selected_lines:
                self.env['procurement.process.line'].create({
                    # 'pp_id': requisition_line.process_id.id,  # Assuming the process ID is already linked
                    'lot_number': lot_number,
                    'product_id': line.product_id.id,
                    'product_uom_qty': line.product_uom_qty,
                    'price_unit': line.price_unit,
                    'uom_id': line.uom_id.id,
                })

                # Optionally, update the requisition lines' remaining_qty or any other field
            for line in selected_lines:
                line.remaining_qty -= line.product_uom_qty

        return True

    # delivery schedule prepare for each line of product

    def delivery_schedule_wizard(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Delivery Schedule'),
            'res_model': 'delivery.schedule.wizard',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_requisition_line': self.id,
                'default_requisition_id': self.requisition_id.id,
                'default_product_id': self.product_id.id,  # Adjust if needed
                'default_uom_id': self.uom_id.id,
                'default_original_qty': self.product_uom_qty,  # Adjust if needed
                'default_selected_qty': self.selected_qty,  # Adjust if needed
            },
        }

    def action_open_wizard_assigned_person(self):
        active_ids = self.env.context.get('active_ids', [])

        if not active_ids:
            raise ValidationError(_("Please Select at list one requisition line."))

        return {

            'type': 'ir.actions.act_window',
            'name': 'Assign Responsible Person',
            'res_model': 'req.assigned.person',
            'view_mode': 'form',
            'view_id': self.env.ref('brac_procurement.view_assign_responsible_person_wizard_form').id,
            'target': 'new',
            'context':
                {
                    'default_requisition_line_ids': [(6, 0, active_ids)]
                }
        }


class PurchaseRequisitionDeliverySchedule(models.Model):
    _name = 'purchase.requisition.delivery.schedule'
    _description = 'Purchase Requisition Delivery Schedule'

    requisition_id = fields.Many2one(
        comodel_name='brac.purchase.requisition',
        string="Requisition Reference",
        required=True,
        ondelete='restrict',
        index=True,
        copy=False)

    requisition_line = fields.Many2one(
        comodel_name='brac.purchase.requisition.line',
        string=" Requisition Line Ref",
        required=True,
        index=True,
        copy=False
    )

    product_id = fields.Many2one('product.product', string='Product', required=True, ondelete='restrict')
    assign_person = fields.Many2one('hr.employee', string='Assigned Person', required=False, ondelete='restrict')
    outside_person = fields.Text(string='Assigned Person Outside', tracking=True)
    delivery_person = fields.Text(string='Delivery Man')
    assign_person_phone = fields.Text(string='Person Phone')
    delivery_qty = fields.Float(string='Delivery Quantity', required=True)
    assigned_date = fields.Datetime(string='Assigned Date')
    accepted_date = fields.Datetime(string='Accepted Date')
    receive_date = fields.Date(string='Last Date of Delivery', required=True)
    delivery_place = fields.Many2one('stock.warehouse', string='Delivery Location', auto_join=True)
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', store=True)
    remarks = fields.Text(string='Remarks', )

    # Overriding the unlink() method to add custom functionality

    @api.constrains('product_id', 'delivery_qty')
    def _check_product_and_qty(self):
        for schedule in self:
            requisition_line = self.env['brac.purchase.requisition.line'].search([
                ('requisition_id', '=', schedule.requisition_id.id),
                ('product_id', '=', schedule.product_id.id)
            ], limit=1)
            if not requisition_line:
                raise ValidationError(
                    _('The product %s is not listed in the requisition lines.') % schedule.product_id.name)
            if schedule.delivery_qty > requisition_line.product_uom_qty:
                raise ValidationError(_(
                    'The delivery quantity (%s) for product %s exceeds the available quantity (%s) in the requisition line.'
                ) % (schedule.delivery_qty, schedule.product_id.name, requisition_line.product_uom_qty))


class PurchaseRequisition(models.Model):
    _name = 'brac.purchase.requisition'
    _inherit = ['mail.thread', 'log.history.mixin']
    _description = 'Purchase Requisition'
    _order = 'id desc'

    name = fields.Char(string='Reference', required=True, copy=False, tracking=True, readonly=True, default='/')
    initiator = fields.Many2one('res.users', string='Initiator', default=lambda self: self.env.user, auto_join=True,
                                readonly=True)
    purchase_type = fields.Selection(
        [
            ('local', 'Local Purchase'),
            ('central', 'HO'),
            ('factory', 'Factory'),
        ],
        string='Purchase Type',
        default='central',
        required=True
    )
    concern_dept = fields.Many2one('hr.department', string='Concern Department', readonly=False,
                                   domain="[('is_procurement', '=', True)]")

    requisition_date = fields.Date(
        string='Requisition Date ',
        required=True, help='requisition Date.',
        default=datetime.today(), readonly=True
    )
    store_type = fields.Selection([
        ('store', "General Store"),
        ('spare_parts', "Spare Store"),
        ('ho', "Admin Store HO"),
        ('finish_goods', 'Finished Goods'),
        ('spare_store_workshop', 'Spare Sore / Automobile Workshop'),
    ], string='Store', tracking=True, default='store')
    state = fields.Selection([
        ('draft', "Draft"),
        ('approval_pending', "Approval Pending"),
        ('done', "Approved"),
        ('sent_back', 'Sent Back'),
        ('cancel', "cancel"),
    ],
        default='draft', string="State", tracking=True,
        required=True, readonly=True
    )

    remarks = fields.Text(translate=True)

    product_cat_id = fields.Many2one('product.category', string='Product Category', tracaking=True, capy=False)

    warehouse_id = fields.Many2one('stock.warehouse', string='Warehouse')

    line_ids = fields.One2many(
        comodel_name='brac.purchase.requisition.line',
        inverse_name='requisition_id',
        string="Purchase Requisition Line",
        copy=True, auto_join=True
    )

    requesting_dept = fields.Many2one('hr.department', string="Requesting Department")

    delivery_schedule_ids = fields.One2many(
        comodel_name='purchase.requisition.delivery.schedule',
        inverse_name='requisition_id',
        string="Delivery Schedules",
        copy=True, auto_join=True
    )

    approval_history_ids = fields.One2many(
        comodel_name='req.approval.history',
        inverse_name='requisition_id',
        string="Approval History",
        copy=True, auto_join=True
    )
    approval_history_new_ids = fields.One2many(
        'approval.history',
        'res_id',
        string="Approval History New",
        domain=lambda self: [('res_model', '=', self._name), ('company_id', '=', self.company_id.id)],
    )
    approval_config_id = fields.Many2one(
        'approval.config', string='Approval TOA',
        domain="[('approval_type', '=', 'requisition'), ('approval_subtype', '=', purchase_type), ('company_id', '=', company_id), ('approval_dept', '=', concern_dept)]", copy=False
    )

    stage_id = fields.Many2one(
        "approval.line",
        "Approval Stage",
        domain="[('config_id', '=', approval_config_id), ('config_id', '!=', False)]",
        copy=False,
        tracking=True,
    )

    is_user_approver = fields.Boolean(
        string='Is User Approver',
        compute='_compute_is_user_approver'
    )
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, tracking=True)
    action_type = fields.Selection(
        [
            ('create', 'Create'),
            ('authorized', 'Authorized'),
            ('sent_back', 'Sent Back'),
            ('review', 'Review'),
            ('cancel', 'Cancel'),
            ('draft', 'Reset to Draft'),
            ('confirmed', 'Confirm'),
            ('posted', 'Post'),
            ('paid', 'Paid'),
        ],
        string='Action Type',
        compute='_compute_action_type',
        store=False,
    )

    rfq_ids = fields.Many2many('request.for.quotation', compute='compute_rfq_ids')
    rfq_count = fields.Integer(compute='compute_rfq_ids')

    process_ids = fields.Many2many('procurement.process', compute='compute_process_ids')
    process_count = fields.Integer(compute='compute_process_ids')

    processing_status = fields.Selection(
        [
            ('pending', 'Pending'),
            ('partial', 'Partial'),
            ('done', 'Done')
        ], compute='compute_process_ids'
    )
    is_review = fields.Boolean(string='Is Review', default=False)

    # store_type = fields.Selection([
    #     ('store', "Store"),
    #     ('spare_parts', "Spare Parts"),
    #     ('ho', "HO"),
    #     ('finish_goods', 'Finish Goods'),
    # ], string='Store', tracking=True, default='store')

    required_date = fields.Date(string="Required Date")

    lead_time = fields.Integer(
        string="Lead Time (Days)",
        compute="_compute_lead_time",
        store=True,
    )
    last_line_serial = fields.Integer(string="Last Line Serial", default=0)
    total_amount = fields.Float(string="Total Amount", compute='_compute_total_amount', store=True)

    @api.depends('line_ids')
    def _compute_total_amount(self):
        for record in self:
            total = sum(line.subtotal for line in record.line_ids)
            record.total_amount = total

    def keep_sendback_history(self, first_stage, note):

        self._log_history(
            action_type='review',
            stage_id=self.stage_id.id,
            to_stage_id=first_stage.id if first_stage else False,
            note=_("%s by %s") % (note, self.env.user.name)
        )

    @api.depends("requisition_date", "required_date")
    def _compute_lead_time(self):
        for rec in self:
            if rec.requisition_date and rec.required_date:
                delta = rec.required_date - rec.requisition_date
                rec.lead_time = delta.days
            else:
                rec.lead_time = 0

    @api.depends('approval_history_new_ids.action_type', 'approval_history_new_ids.create_date')
    def _compute_action_type(self):
        for record in self:
            # Sort by create_date descending to get the latest
            histories = record.approval_history_new_ids.sorted(lambda h: h.create_date or fields.Datetime.now(),
                                                               reverse=True)
            record.action_type = histories[0].action_type if histories else False

    @staticmethod
    def report_delivery_custom_date(date_time):
        """This method will return the delivery date of the record with + 6 hours from date_time value"""
        delivery_date = date_time + timedelta(hours=6)
        return delivery_date.strftime('%d-%m-%Y %I:%M %p')

    def get_record_url(self):
        """Prepare current item url."""
        # Retrieve the base URL
        base_url = request.httprequest.host_url

        # Define your parameters
        record_id = self.id
        model_name = self._name
        # Replace with the actual menu and action IDs for your case+
        menu_id = 322  # Example menu_id

        # Construct URL
        params = {
            'id': record_id,
            'model': model_name,
            'view_type': 'form',
            'menu_id': menu_id
        }
        query_string = parse.urlencode(params)
        record_url = f"{base_url}web?#" + query_string

        return record_url

    @api.onchange('purchase_type', 'concern_dept', 'company_id')
    def _onchange_approval_config_id(self):
        for rec in self:
            domain = [
                ('approval_type', '=', 'requisition'),
                ('company_id', '=', rec.company_id.id),
                ('approval_subtype', '=', rec.purchase_type),
                ('approval_dept', '=', rec.concern_dept.id),
            ]
            return {'domain': {'approval_config_id': domain}}

    def unlink(self):
        for record in self:
            if record.state != 'draft':
                raise UserError(_("You cannot delete a record that is not in draft state."))

        # Adjusted field name
        self.mapped('line_ids').unlink()

        return super(PurchaseRequisition, self).unlink()

    def action_send_email(self, next_stage, initiator=None):
        """Send mail to Next approver with RFQ Item visit link"""
        self.ensure_one()
        state = self.env.context.get('state')
        template = self.env.ref('brac_procurement.req_send_mail_template')
        # prepare current website url
        current_url = self.get_record_url()
        if not template:
            raise UserError("Email template not found!")

        approval_config = self.approval_config_id
        if not approval_config:
            raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))
        if initiator:
            approval_user_emails = [email_list.email for email_list in initiator]
        else:
            approval_user_emails = [email_list.email for email_list in next_stage.user_ids]
        template.send_mail(
            self.id,
            email_values={
                'email_to': ','.join(approval_user_emails),
                'email_from': self.env.user.email if self.env.user.email else self.company_id.email,
                'subject': "Purchase Requisition approval mail",
                'body_html': Markup(
                    f"""Dear Sir / Madam,  
                            <p>
                                A Requisition is waiting ({'Done' if state else next_stage.name}) for your approval</br> 
                                Please click on the link below to see the requisition. </br>
                                <a target="_blank" href='{current_url}'>REQ Link</a>
                            </p>
                        """
                ),
            }, force_send=True,
        )

    @api.onchange('approval_config_id')
    def onchange_approval_config_id(self):
        for rec in self:

            if rec.approval_config_id:
                rec.stage_id = self.env["approval.line"].search([('config_id', '=', rec.approval_config_id.id)],
                                                                limit=1).id
            # rec.concern_dept = rec.approval_config_id.approval_dept.id

    def compute_rfq_ids(self):
        for rec in self:
            rec.rfq_ids = self.line_ids.rfq_line_ids.mapped('rfq_id')
            rec.rfq_count = len(self.line_ids.rfq_line_ids.mapped('rfq_id'))

    def compute_process_ids(self):
        for rec in self:
            process_ids = self.line_ids.procurement_process_line_ids.mapped('pp_id') + self.env[
                'procurement.process'].search([('requisition_ids', '=', rec.id)])
            rec.process_ids = process_ids
            rec.process_count = len(set(process_ids))
            if all(not line.procurement_process_line_ids.filtered(lambda line: line.pp_id.state != 'cancel') for line in
                   rec.line_ids):
                rec.processing_status = 'pending'
            elif all(line.procurement_process_line_ids.filtered(lambda line: line.pp_id.state != 'cancel') for line in
                     rec.line_ids):
                rec.processing_status = 'done'
            elif any(line.procurement_process_line_ids.filtered(lambda line: line.pp_id.state != 'cancel') for line in
                     rec.line_ids):
                rec.processing_status = 'partial'

    def get_rfq_action(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Request For Quotation',
            'res_model': 'request.for.quotation',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.rfq_ids.ids)],
            'context': "{'create': False}"
        }

    @api.onchange('requisition_id')
    def _onchange_requisition_id(self):
        """Apply category-based product domain dynamically."""
        if self.requisition_id and self.requisition_id.product_cat_id:
            return {
                'domain': {
                    'product_id': [('categ_id', '=', self.requisition_id.product_cat_id.id)]
                }
            }
        else:
            # No category selected → allow all products
            return {
                'domain': {'product_id': []}
            }

    def get_pp_action(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Procurement Process',
            'res_model': 'procurement.process',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.process_ids.ids)],
            'context': "{'create': False}"
        }

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _("New")) == _("New"):
                requested_date = datetime.today().date()
                company_id = vals.get('company_id') or self.env.company.id
                new_seq = self.env['ir.sequence'].with_company(company_id).next_by_code('brac.purchase.requisition',
                                                                                        requested_date) or '/'
                vals['name'] = new_seq
        return super(PurchaseRequisition, self).create(vals_list)

    def review_requisition(self):
        self.ensure_one()
        if all(line.po_quantity > 0 for line in self.line_ids):
            raise ValidationError("PO generated For Purchase Requisition. You can't Review this Requisition.")
        return {
            'type': 'ir.actions.act_window',
            'name': _('REQ Review'),
            'res_model': 'req.review.wizard',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'requisition_id': self.id,
            },
        }

    def generate_procurement_process(self):
        # Check that all selected requisitions are in the "done" state
        if any(req.state != 'done' for req in self):
            raise ValidationError(
                _('You cannot create a Procurement Process for a requisition that is not in the "Done" state.')
            )

        # Reference to the form view for the procurement process
        res = self.env.ref('brac_procurement.view_procurement_process_form')

        # Collect remarks from all requisitions and filter out False or None values
        valid_remarks = filter(None, self.mapped('remarks'))
        concatenated_remarks = ', '.join(valid_remarks)

        # Prepare requisition line data for the procurement process based on remaining quantity
        requisition_line_data = []
        requisition_item_ids = []  # For the Many2many field
        for requisition in self:
            for line in requisition.line_ids:
                # Calculate remaining quantity
                remaining_qty = line.product_uom_qty - line.total_procure_qty

                # Only create line if there's remaining quantity to procure
                if remaining_qty > 0:
                    requisition_line_data.append((0, 0, {
                        'requisition_line_id': line.id,  # Make sure this line is included
                        'product_uom_qty': remaining_qty,  # Use remaining quantity instead of original quantity
                        'product_id': line.product_id.id,
                        'price_unit': line.price_unit,
                        'selected': False,  # Default value
                        'specification': line.specification,
                        'uom_id': line.uom_id.id,
                        'subtotal': line.price_unit * remaining_qty,  # Recalculate subtotal based on remaining qty
                        'is_processed': False,  # Default value
                        'remarks': line.remarks,
                    }))

                    requisition_item_ids.append(line.id)

        # Check if there are any lines with remaining quantity (moved outside the loop)
        if not requisition_line_data:
            raise ValidationError(
                _('There are no requisition lines with remaining quantity to procure. All quantities have already been processed.')
            )

        # Prepare the result dictionary (moved outside the loop)
        result = {
            'name': _('Procurement Process'),
            'view_type': 'form',
            'view_mode': 'form',
            'view_id': res.id if res else False,
            'res_model': 'procurement.process',
            'type': 'ir.actions.act_window',
            'target': 'current',
            'context': {
                'default_requisition_ids': self.ids,  # List of selected requisition IDs
                'default_remarks': concatenated_remarks,  # Use concatenated remarks
                'default_requisition_line_ids': requisition_line_data,
                'default_requisition_item_ids': [(6, 0, requisition_item_ids)],
                'skip_onchange': True,
            },
        }

        return result

    def add_product_line(self):
        for rec in self:
            self.env['purchase.requisition.line'].create({
                'requisition_id': rec.id,
                'product_id': False,  # Default value or required initial value
                'product_uom_qty': 0,
                'uom_id': self.env['uom.uom'].search([], limit=1).id,
                'price_unit': 0,
            })

    @api.model
    def _default_product_id(self):
        return self.env['product.product'].search([], limit=1)

    def action_approval_cancel(self):
        for records in self:
            if records.state == 'done':
                raise ValidationError("You cannot cancel Approval Data in 'Done' stage")
            records.state = 'cancel'

    def approve_requisition(self):

        # Continue with other validations
        for record in self:
            if record.state != 'approval_pending':
                raise ValidationError(_(f"{record.name} you need to Select Approval Pending item."))
            if record.approval_config_id.id != self[0].approval_config_id.id:
                raise ValidationError(_(f"{record.name} you need to select same Approval TOA."))

            if not record.line_ids:
                raise ValidationError(
                    _("No products added to the requisition %s. Please add products to proceed.") % record.name)

            # Validation: Check if the approval config exists based on approval_type and approval_subtype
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

            # Log to generic approval history
            record._log_history(
                action_type='authorized',
                stage_id=record.stage_id.id,
                to_stage_id=next_stage.id if next_stage else False,
                note=_("Approved by %s") % self.env.user.name
            )

            if next_stage and self.env.user in record.stage_id.user_ids:
                # Check if the next stage is the final stage

                # If the next stage is the final stage, mark the requisition as done
                record.write({'stage_id': next_stage.id, 'state': 'approval_pending'})
                record.line_ids.state = 'approval_pending'

                # send mail to next approver
                if next_stage.is_email_send:
                    record.action_send_email(next_stage)
                if record.initiator and next_stage:
                    record.action_send_email(next_stage, record.initiator)

            elif next_stage and self.env.user not in next_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")
            elif record.state == 'approval_pending':
                delivery_line_ids = self.env['purchase.requisition.delivery.schedule'].search(
                    [('requisition_id.id', '=', record.id)]
                )
                for line in delivery_line_ids:
                    line.assigned_date = datetime.today().date()

                record.write({'state': 'done'})
                record.line_ids.state = 'done'
                if record.initiator and current_stage_sequence:
                    record.with_context(state=record.state).action_send_email(record.stage_id, record.initiator)
            else:
                # If no next stage, raise an error (this should technically not happen)
                raise ValidationError(_("No Approval Remaining"))

    def send_back_note(self):
        """Open wizard to capture send-back note"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Send Back Note'),
            'res_model': 'send.back.wizard',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_note': '',
                'active_id': self.id,
                'active_model': self._name
            },
        }

    def confirm_requisition(self):
        for rec in self:
            for line in rec.line_ids:
                if line.price_unit <= 0:
                    raise ValidationError(
                        _('Unit Price must be greater than 0 for product: %s') % (
                                    line.product_id.display_name or 'Unknown Product')
                    )
            rec.state = 'approval_pending'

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

    def action_open_wizard(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Purchase Requisition Wizard'),
            'res_model': 'purchase.requisition.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('brac_procurement.view_purchase_requisition_wizard_form').id,
            'target': 'new',
            'context': {
                'active_id': self.id
            }
        }

    def action_generate_rfq(self):
        for requisition in self:
            rfq = self.env['request.for.quotation'].create({
                # 'name': requisition.name,
                'initiator': requisition.initiator.id,
                'requisition_date': fields.Date.today(),
                'state': 'draft',
                'procurement_method': requisition.procurement_mathod,
            })

            for line in requisition.line_ids:
                self.env['request.for.quotation.line'].create({
                    'product_id': line.product_id.id,
                    'product_uom_qty': line.product_uom_qty,
                    'price_unit': line.price_unit,
                    'rfq_id': rfq.id,
                    'lot_number': self._generate_lot_number(),
                })

        return True

    def action_generate_ssdp(self):
        # Loop through each procurement process
        for rquisition in self:
            # Create the RFQ record
            ssdp_name = self.env['ir.sequence'].next_by_code('single.source.req', datetime.today()) or '/'
            sss = self.env['single.source.req'].create({
                'name': ssdp_name,  # Set the name of the REQ
                'initiator': rquisition.initiator.id,  # Set the initiator
                # 'requisition_date': fields.Date.today(),  # Set the requisition date
                'req_id': self.id,
                'state': 'draft',  # Initial state of the RFQ
                # 'procurement_method': procurement.procurement_method,  # Set the procurement method
                # 'procurement_id': procurement.id,  # Link to procurement process if necessary
            })

            # Loop through each procurement line and create corresponding RFQ lines
            for line in rquisition.line_ids:
                self.env['single.source.req.line'].create({
                    # 'lot_number': line.lot_number,
                    'req_id': line.requisition_id.id,  # Procurement Pprocess reference
                    'req_line_id': line.id,  # Procurement Pprocess Line reference
                    'product_id': line.product_id.id,  # Product
                    'specification': line.specification,
                    'product_uom_qty': line.product_uom_qty,  # Quantity
                    'price_unit': line.price_unit,  # Unit price
                    'uom_id': line.uom_id.id,  # Unit of measure
                    'remarks': line.remarks,
                    'subtotal': line.subtotal,
                    'sss_id': sss.id,  # Link to the SSDP
                    'requisition_id': line.requisition_id.id,
                    'requisition_line_id': line.requisition_line_id.id,
                })
            rquisition.write({
                'state': 'done'
            })

            # Optionally, log or return the RFQ
        return sss

    def create_ssdp(self):
        """Generate Framework Agreement with send context
        """
        # if self.rfq_id.procurement_method == 'framework_purchase':
        return {
            'type': 'ir.actions.act_window',
            'name': _('Single Source Derect Purchase'),
            'res_model': 'single.source.req',
            'target': 'current',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_req_id': self.id,
                'default_initiator': self.initiator.employee_id.id,
                'state': 'draft',
                'default_line_ids': [
                    (0, 0, {
                        'product_id': line.product_id.id,
                        'specification': line.specification,
                        'product_uom_qty': line.product_uom_qty,
                        'requisition_line_id': line.id,
                        'requisition_id': self.id,
                        'price_unit': line.price_unit,
                        'uom_id': line.uom_id.id
                    }) for line in self.line_ids
                ]

            }
        }
