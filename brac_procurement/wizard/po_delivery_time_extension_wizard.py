from odoo import fields, models, _


class PODeliveryTimeExtensionWizard(models.TransientModel):
    _name = 'po.delivery.schedule.wizard'
    _description = 'PO Delivery Time Extension Wizard'

    receive_date = fields.Date(string='New Receive Date')
    po_receive_date = fields.Date(string='Purchase Order Receive Date')
    po_line_id = fields.Many2one(
        'purchase.order.line',
        string='Purchase Order Line'
    )
    delivery_schedule_id = fields.Many2one(
        comodel_name='purchase.delivery.schedule',
        string="Delivery Schedules"
    )
    purchase_id = fields.Many2one(
        comodel_name='purchase.order',
        string="Purchase Order"
    )

    def delivery_time_extension(self):
        self.ensure_one()
        self.delivery_schedule_id.date = self.receive_date
