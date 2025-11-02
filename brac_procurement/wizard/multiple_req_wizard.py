from odoo import models, fields, api
from odoo.exceptions import ValidationError

import logging, random

_logger = logging.getLogger(__name__)

class ReqOrderLineWizard(models.TransientModel):
    _name = 'req.order.line.wizard'
    _description = 'Wizard to display Purchase Order Lines'

    selected = fields.Boolean(string='Selected')
    wizard_id = fields.Many2one('req.order.wizard', string='Wizard')
    order_id = fields.Many2one('brac.purchase.requisition', string='Order Reference')
    product_id = fields.Many2one('product.product', string='Product')
    product_uom_qty = fields.Float(string='Quantity')
    selected_qty = fields.Float(string='Selected Quantity')
    remaining_qty = fields.Float(string='Remaining Quantity', compute='_compute_remaining_qty', store=True)
    price_unit = fields.Float(string='Unit Price')

    @api.constrains('selected_qty')
    def _check_selected_qty(self):
        for line in self:
            if line.selected_qty > line.product_uom_qty:
                raise ValidationError("Selected Quantity cannot be greater than Available Quantity.")

    @api.depends('product_uom_qty', 'selected_qty')
    def _compute_remaining_qty(self):
        for line in self:
            line.remaining_qty = line.product_uom_qty - line.selected_qty


class ReqOrderWizard(models.TransientModel):
    _name = 'req.order.wizard'
    _description = 'Wizard to display selected Purchase Requisitions and their Order Lines'

    initiator = fields.Many2one('res.users', string='Initiator', auto_join=True)
    requisition_date = fields.Date(string='Requisition ', required=True, help='requisition Date.')
    sale_order_ids = fields.Many2many('brac.purchase.requisition', string='Purchase Requisition')
    sale_order_line_ids = fields.One2many(
        comodel_name='req.order.line.wizard',
        inverse_name='wizard_id',
        string='Req Order Lines'
    )
    procurement_method = fields.Selection([
        ('quotation_method', 'Quotation Method'),
        ('framework_purchase', 'Framework Purchase'),
        ('direct_purchase', 'Direct Purchase'),
        ('ltm', 'LTM'),
        ('dp-ss', 'DP-SS'),
        ('otm', 'OTM'),
    ], string='Purchase Type', required=True,  default='quotation_method')



    # @api.onchange('sale_order_ids')
    # def _onchange_sale_order_ids(self):
    #     if self.sale_order_ids:
    #         new_order_lines = []
    #         existing_lines = set()  # To track existing lines and prevent duplicates
    #         for requisition in self.sale_order_ids:
    #             # Fetch the purchase requisition based on some condition, here it's the `name` field
    #             purchase_requisition = self.env['purchase.requisition'].search([('name', '=', requisition.name)],
    #                                                                            limit=1)
    #
    #             if purchase_requisition:
    #                 for line in purchase_requisition.line_ids:
    #                     # Create a unique identifier for each line
    #                     line_key = (line.product_id.id, line.product_uom_qty, line.price_unit)
    #                     if line_key not in existing_lines:
    #                         existing_lines.add(line_key)
    #                         new_order_lines.append((0, 0, {
    #                             'order_id': requisition.id,
    #                             'product_id': line.product_id.id,
    #                             'product_uom_qty': line.product_uom_qty,
    #                             'price_unit': line.price_unit,
    #                             # Add more fields as needed
    #                         }))
    #
    #         self.sale_order_line_ids = new_order_lines
    #     else:
    #         self.sale_order_line_ids = []

    # @api.model
    # def default_get(self, fields):
    #     res = super(ReqOrderWizard, self).default_get(fields)
    #     purchase_requisition_ids = self.env.context.get('active_ids', [])
    #     # selected_records = self.env['purchase.requisition'].browse(active_ids)
    #
    #     if purchase_requisition_ids:
    #         purchase_requisitions = self.env['purchase.requisition'].browse(purchase_requisition_ids)
    #         lines = []
    #         for requisition in purchase_requisitions:
    #             for line in requisition.line_ids:
    #                 lines.append((0, 0, {
    #                     'order_id': requisition.id,
    #                     'product_id': line.product_id.id,
    #                     'product_uom_qty': line.product_uom_qty,
    #                     'price_unit': line.price_unit,
    #                 }))
    #         res.update({
    #             'sale_order_ids': [(6, 0, purchase_requisition_ids)],
    #             'sale_order_line_ids': lines,
    #         })
    #     return res

    @api.model
    def default_get(self, fields):
        res = super(ReqOrderWizard, self).default_get(fields)
        purchase_requisition_ids = self.env.context.get('active_ids', [])

        if purchase_requisition_ids:
            purchase_requisitions = self.env['brac.purchase.requisition'].browse(purchase_requisition_ids)
            lines = []
            for requisition in purchase_requisitions:
                for line in requisition.line_ids:
                    lines.append((0, 0, {
                        'order_id': requisition.id,
                        'product_id': line.product_id.id,
                        'product_uom_qty': line.product_uom_qty,
                        'price_unit': line.price_unit,
                    }))
            res.update({
                'sale_order_ids': [(6, 0, purchase_requisition_ids)],
                'sale_order_line_ids': lines,
            })
        return res

    # @api.onchange('sale_order_ids')
    # def _onchange_sale_order_ids(self):
    #     if self.sale_order_ids:
    #         new_order_lines = []
    #         existing_lines = set()  # To track existing lines and prevent duplicates
    #
    #         for requisition in self.sale_order_ids:
    #             purchase_requisition = self.env['purchase.requisition'].search([('name', '=', requisition.name)],
    #                                                                            limit=1)
    #
    #             if purchase_requisition:
    #                 for line in purchase_requisition.line_ids:
    #                     line_key = (line.product_id.id, line.product_uom_qty, line.price_unit)
    #                     if line_key not in existing_lines:
    #                         existing_lines.add(line_key)
    #                         new_order_lines.append((0, 0, {
    #                             'order_id': requisition.id,
    #                             'product_id': line.product_id.id,
    #                             'product_uom_qty': line.product_uom_qty,
    #                             'price_unit': line.price_unit,
    #                         }))
    #
    #         self.sale_order_line_ids = new_order_lines
    #     else:
    #         self.sale_order_line_ids = []
    @api.onchange('sale_order_ids')
    def _onchange_sale_order_ids(self):
        if self.sale_order_ids:
            new_order_lines = []
            existing_lines = set()  # To track existing lines and prevent duplicates

            # Clear existing lines
            self.sale_order_line_ids = [(5, 0, 0)]

            for requisition in self.sale_order_ids:
                purchase_requisition = self.env['brac.purchase.requisition'].search([('name', '=', requisition.name)],
                                                                               limit=1)

                if purchase_requisition:
                    for line in purchase_requisition.line_ids:
                        line_key = (line.product_id.id, line.product_uom_qty, line.price_unit)

                        # Add a condition to skip lines with remaining_qty = 0
                        if line_key not in existing_lines and line.remaining_qty > 0:
                            existing_lines.add(line_key)
                            new_order_lines.append((0, 0, {
                                'order_id': requisition.id,
                                'product_id': line.product_id.id,
                                'product_uom_qty': line.product_uom_qty,
                                'remaining_qty': line.remaining_qty,
                                'price_unit': line.price_unit,
                            }))

            self.sale_order_line_ids = new_order_lines
        else:
            self.sale_order_line_ids = []

    def process_selected_lines(self):
        selected_lines = self.sale_order_line_ids.filtered(lambda l: l.selected)

        if not selected_lines:
            # Handle the case where no lines are selected
            _logger.info('No lines selected for processing.')
            return

        # Example processing logic
        for line in selected_lines:
            # Access data from each selected line
            order_id = line.order_id.id
            product_id = line.product_id.id
            product_uom_qty = line.product_uom_qty
            price_unit = line.price_unit

            # Example: Print selected lines or process them
            _logger.info('Processing line: Order ID: %s, Product ID: %s, Quantity: %s, Unit Price: %s',
                         order_id, product_id, product_uom_qty, price_unit)



    # def generate_lot_number(self):
    #     try:
    #         lot_number = self.env['ir.sequence'].next_by_code('seq.lot.number')
    #         if not lot_number:
    #             raise ValidationError("Sequence for Lot Number not found.")
    #         return lot_number
    #     except Exception as e:
    #         _logger.error("Error generating lot number: %s", e)
    #         # Implement fallback or default behavior if needed
    #         return 'LOT-000'

    # def action_generate_rfq(self):
    #     for requisition in self:
    #         # Generate the lot number using the existing sequence
    #         lot_number = self.env['ir.sequence'].next_by_code('seq.lot.number')
    #         if not lot_number:
    #             raise ValidationError("Sequence for Lot Number not found.")

    def action_generate_rfq(self):
        for requisition in self:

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
            # Create RFQ
            rfq = self.env['request.for.quotation'].create({
                # 'lot_number': self.env['ir.sequence'].create({
                #     'code': 'seq.lot.number',
                #     'name': 'Lot Number Sequence',
                #      }).id,
                'lot_number': lot_number,
                'initiator': requisition.initiator.id,
                'requisition_date': fields.Date.today(),
                'state': 'draft',
                'procurement_method': requisition.procurement_method,
            })

            # Filter selected lines
            selected_lines = requisition.sale_order_line_ids.filtered(lambda l: l.selected)

            for line in selected_lines:
                # Create RFQ lines
                self.env['request.for.quotation.line'].create({
                    'product_id': line.product_id.id,
                    'product_uom_qty': line.selected_qty,
                    'price_unit': line.price_unit,
                    'rfq_id': rfq.id,
                })

                # Update the remaining_qty in all matching PurchaseRequisitionLine records
                purchase_lines = self.env['brac.purchase.requisition.line'].search([
                    ('requisition_id', '=', line.order_id.id),
                    ('product_id', '=', line.product_id.id)
                ])

                for purchase_line in purchase_lines:
                    purchase_line.selected_qty -= line.selected_qty  # Subtract the selected quantity from the remaining quantity

        return True


    #
    # def _generate_lot_number(self):
    #     return 'LOT-' + str(random.randint(1000, 9999))