from odoo import api, fields, models, _
from odoo.exceptions import UserError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    service_receipt_ids = fields.One2many(
        'service.receipt.note',
        'purchase_order_id',
        string='Service Receipts'
    )
    srn_count = fields.Integer(
        string='SRN Count',
        compute='_compute_srn_count'
    )
    has_service_products = fields.Boolean(
        string='Has Service Products',
        compute='_compute_has_service_products'
    )

    @api.depends('service_receipt_ids')
    def _compute_srn_count(self):
        for order in self:
            order.srn_count = len(order.service_receipt_ids)

    @api.depends('order_line.product_id.type')
    def _compute_has_service_products(self):
        for order in self:
            order.has_service_products = any(
                line.product_id.type == 'service'
                for line in order.order_line
            )

    def _create_picking(self):
        # Original logic for stockable products
        pickings = super()._create_picking()

        # Create service receipts for service products
        for order in self:
            service_lines = order.order_line.filtered(
                lambda l: l.product_id.type == 'service'
            )

            if service_lines:
                # Create Service Receipt Note instead of stock picking
                srn_vals = {
                    'purchase_order_id': order.id,
                    'partner_id': order.partner_id.id,
                    'date': fields.Datetime.now(),
                    'user_id': self.env.user.id,
                    'line_ids': [(0, 0, {
                        'product_id': line.product_id.id,
                        'description': line.name,
                        'quantity': line.product_qty,
                        'unit_price': line.price_unit,
                        'purchase_line_id': line.id,
                    }) for line in service_lines]
                }

                self.env['service.receipt.note'].create(srn_vals)

        return pickings

    def action_create_service_receipt(self):
        self.ensure_one()

        service_lines = self.order_line.filtered(
            lambda l: l.product_id.type == 'service'
        )

        if not service_lines:
            raise UserError(_("No service products found in this purchase order."))

        # Check if SRN already exists for this PO
        existing_srn = self.service_receipt_ids.filtered(
            lambda s: s.state in ['draft', 'received']
        )

        if existing_srn:
            # Return existing SRN
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'service.receipt.note',
                'res_id': existing_srn[0].id,
                'view_mode': 'form',
                'target': 'current',
                'name': _('Service Receipt Note'),
            }

        # Create new SRN
        srn_vals = {
            'purchase_order_id': self.id,
            'partner_id': self.partner_id.id,
            'date': fields.Datetime.now(),
            'user_id': self.env.user.id,
            'line_ids': [(0, 0, {
                'product_id': line.product_id.id,
                'description': line.name,
                'quantity': line.product_qty,
                'unit_price': line.price_unit,
                'purchase_line_id': line.id,
            }) for line in service_lines]
        }

        srn = self.env['service.receipt.note'].create(srn_vals)

        # Show notification
        self.message_post(body=_("Service Receipt Note created: %s") % srn.name)

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'service.receipt.note',
            'res_id': srn.id,
            'view_mode': 'form',
            'target': 'current',
            'name': _('Service Receipt Note'),
        }

    def action_view_service_receipts(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Service Receipt Notes'),
            'res_model': 'service.receipt.note',
            'view_mode': 'list,form',
            'domain': [('purchase_order_id', '=', self.id)],
            'context': {'default_purchase_order_id': self.id},
        }
