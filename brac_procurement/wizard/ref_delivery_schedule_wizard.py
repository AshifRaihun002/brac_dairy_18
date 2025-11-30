from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class RFQDeliveryScheduleWizard(models.TransientModel):
    _name = 'rfq.delivery.schedule.wizard'
    _description = 'RFQ Delivery Schedule Wizard'

    rfq_id = fields.Many2one(
        comodel_name='request.for.quotation',
        string="RFQ Reference",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False)

    rfq_line = fields.Many2one(
        comodel_name='request.for.quotation.line',
        string=" Request For Quotation Line",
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
    assign_person_phone = fields.Text(string="Assigned Person Number:")
    delivery_man_outside = fields.Text(string="Delivery Person")
    delivery_person_phone= fields.Text(string="Delivery Person Phone")
    original_qty = fields.Float(string='Quantity', required=True, readonly=True)
    selected_qty = fields.Float(string='Selected Quantity', readonly=True)
    remaining_qty = fields.Float('remaining qty', compute='_compute_remaining_qty')
    delivery_qty = fields.Float(string='Delivery Quantity')
    assigned_date = fields.Datetime(string='Assigned Date')
    accepted_date = fields.Datetime(string='Accepted Date')
    receive_date = fields.Datetime(string='Last date of delivery', required=True)
    delivery_place = fields.Many2one('stock.warehouse', string='Delivery Location', auto_join=True)
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', compute='_compute_uom_id', store=True)
    remarks = fields.Text(string='Remarks', )

    @api.onchange('assign_person')
    def _onchange_assign_person(self):
        if self.assign_person:
            self.assign_person_phone = self.assign_person.mobile_phone or ''
        else:
            self.assign_person_phone = ''

    @api.depends('selected_qty', 'original_qty')
    def _compute_remaining_qty(self):
        for record in self:
            # Calculate the remaining quantity
            record.remaining_qty = record.original_qty - record.selected_qty

    @api.constrains('delivery_qty')
    def _check_delivery_qty(self):
        for record in self:
            remaining_qty = record.original_qty - record.selected_qty
            if record.delivery_qty > remaining_qty:
                raise ValidationError(
                    _("Delivery quantity exceeds the available quantity! Remaining quantity is %s." % remaining_qty))

    def action_create_delivery_schedule_rfq(self):
        self.ensure_one()

        # Check if delivery_qty is within allowed limits
        if self.delivery_qty <= 0:
            raise ValidationError(_("Delivery quantity must be greater than zero."))

        # Ensure that delivery_qty does not exceed the remaining quantity
        remaining_qty = self.original_qty - self.selected_qty
        if self.delivery_qty > remaining_qty:
            raise ValidationError(_("Delivery quantity exceeds the available quantity!"))

        # Create the delivery schedule
        delivery_schedule = self.env['request.for.quotation.delivery.schedule'].create({
            'rfq_id': self.rfq_id.id,
            'rfq_line_id': self.rfq_line.id,
            'product_id': self.product_id.id,
            'uom_id': self.uom_id.id,
            'assign_person': self.assign_person.id,
            'outside_person': self.outside_person,
            'delivery_qty': self.delivery_qty,
            'assigned_date': self.assigned_date,
            'accepted_date': self.accepted_date,
            'receive_date': self.receive_date,
            'delivery_place': self.delivery_place.id,
            'remarks': self.remarks,
        })
