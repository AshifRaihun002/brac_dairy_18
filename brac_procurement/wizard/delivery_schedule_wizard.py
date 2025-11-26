from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class DeliveryScheduleWizard(models.TransientModel):
    _name = 'delivery.schedule.wizard'
    _description = 'Delivery Schedule Wizard'

    requisition_id = fields.Many2one(
        comodel_name='brac.purchase.requisition',
        string="Requisition Reference",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False)

    requisition_line = fields.Many2one(
        comodel_name='brac.purchase.requisition.line',
        string=" Requisition Line Ref",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )

    product_id = fields.Many2one('product.product', string='Product', required=True, ondelete='restrict')
    assign_person = fields.Many2one('hr.employee', string='Assigned Person(own)', required=False, ondelete='restrict')
    outside_person = fields.Text(string='Assigned Person Outside', tracking=True)
    assign_person_type = fields.Selection([
        ('own', "OWN"),
        ('other', "Outside"),
    ], default='own', string="Person Type", tracking=True, required=True, readonly=False
    )
    assign_person_phone = fields.Text(string='Person Phone')
    original_qty = fields.Float(string='Quantity', required=True, readonly=True)
    selected_qty = fields.Float(string='Selected Quantity', required=True, readonly=True)
    delivery_qty = fields.Float(string='Delivery Quantity', required=False, compute='_compute_remaining_qty', store=True, readonly=False)
    assigned_date = fields.Datetime(string='Assigned Date')
    accepted_date = fields.Datetime(string='Accepted Date')
    receive_date = fields.Datetime(string='Last date of delivery', required=True)
    delivery_place = fields.Many2one('stock.warehouse', string='Delivery Location', auto_join=True)
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', compute='_compute_uom_id', store=True)
    remarks = fields.Text(string='Remarks',)

    @api.onchange('assign_person')
    def _person_phone(self):
        for rec in self:
            if rec.assign_person:
                rec.assign_person_phone =  rec.assign_person.mobile_phone

    @api.depends('selected_qty', 'original_qty')
    def _compute_remaining_qty(self):
        for record in self:
            # Calculate the remaining quantity
            record.delivery_qty = record.original_qty - record.selected_qty

    @api.constrains('delivery_qty')
    def _check_delivery_qty(self):
        for record in self:
            remaining_qty = record.original_qty - record.selected_qty
            if record.delivery_qty > remaining_qty:
                raise ValidationError(
                    _("Delivery quantity exceeds the available quantity! Remaining quantity is %s." % remaining_qty))

    def action_create_delivery_schedule(self):
        self.ensure_one()

        # Check if delivery_qty is within allowed limits
        if self.delivery_qty <= 0:
            raise ValidationError(_("Delivery quantity must be greater than zero."))

        # Ensure that delivery_qty does not exceed the remaining quantity
        remaining_qty = self.original_qty - self.selected_qty
        if self.delivery_qty > remaining_qty:
            raise ValidationError(_("Delivery quantity exceeds the available quantity!"))

        # Create the delivery schedule
        delivery_schedule = self.env['purchase.requisition.delivery.schedule'].create({
            'requisition_id': self.requisition_id.id,
            'product_id': self.product_id.id,
            'uom_id': self.uom_id.id,
            'assign_person': self.assign_person.id,
            'outside_person': self.outside_person,
            'assign_person_phone':self.assign_person_phone,
            'delivery_qty': self.delivery_qty,
            'assigned_date': self.assigned_date,
            'accepted_date': self.accepted_date,
            'receive_date': self.receive_date,
            'delivery_place': self.delivery_place.id,
            'remarks':self.remarks,
        })


class PurchaseDeliveryScheduleWizard(models.TransientModel):
    _name = 'purchase.delivery.schedule.wizard'
    _description = 'Purchase Delivery Schedule Wizard'

    purchase_id = fields.Many2one(
        comodel_name='purchase.order',
        string="Purchase Order",
        required=True,
        index=True,
        copy=False)

    order_line = fields.Many2one(
        comodel_name='purchase.order.line',
        string=" Purchase Order Line",
        required=True,
        index=True,
        copy=False
    )

    product_id = fields.Many2one('product.product', string='Product', required=True, ondelete='restrict')
    assign_person = fields.Many2one('hr.employee', string='Assigned Person(own)', required=False, ondelete='restrict')
    outside_person = fields.Text(string='Assigned Person Outside', tracking=True)
    assign_person_type = fields.Selection([
        ('own', "OWN"),
        ('other', "Outside"),
    ], default='own', string="Person Type", tracking=True, required=True, readonly=False
    )
    quantity = fields.Float('Scheduled Quantity', required=True)
    date = fields.Date('Last date of delivery', required=True)
    delivery_place = fields.Many2one('stock.warehouse', string='Delivery Location', auto_join=True)
    remarks = fields.Text(string='Remarks', )

    def action_delivery_schedule(self):
        self.ensure_one()

        # Check if delivery_qty is within allowed limits
        if self.quantity <= 0:
            raise ValidationError(_("Delivery quantity must be greater than zero."))

        # Ensure that delivery_qty does not exceed the remaining quantity
        if self.quantity > self.order_line.remaining_qty:
            raise ValidationError(_("Delivery quantity exceeds the available quantity!"))

        # Create delivery schedule
        self.env['purchase.delivery.schedule'].create({
            'purchase_id': self.purchase_id.id,
            'purchase_order_line': self.order_line.id,
            'product_id': self.product_id.id,
            # 'order_line_id': self.order_line.id,
            'assign_person': self.assign_person.id,
            'outside_person': self.outside_person,
            'quantity': self.quantity,
            'date': self.date,
            'delivery_place': self.delivery_place.id,
            # 'accepted_date': self.accepted_date,
            # 'receive_date': self.receive_date,
            # 'delivery_place': self.delivery_place.id,
        })
