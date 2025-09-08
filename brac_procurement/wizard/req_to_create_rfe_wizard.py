from odoo import api, fields, models

# class PurchaseRequisitionLine(models.Model):
#     _name = 'purchase.requisition.line'
#     _description = 'Purchase Requisition Line'
#
#     requisition_id = fields.Many2one('purchase.requisition', string='Requisition')
#     product_id = fields.Many2one('product.product', string='Product')
#     quantity = fields.Float(string='Quantity')
#     subtotal = fields.Float(string='Subtotal')



class PurchaseRequisitionWizard(models.Model):
    _name = 'purchase.requisition.wizard'
    _description = 'Purchase Requisition Wizard'

    product_id = fields.Many2one('product.product', string='Product')
    product_uom_qty = fields.Float(string='Quantity')
    subtotal = fields.Float(string='Subtotal')

    requisition_id = fields.Many2one('brac.purchase.requisition', string='Requisition', readonly=True)
    line_ids = fields.One2many('brac.purchase.requisition.line', 'requisition_id', string='Lines')

    @api.model
    def default_get(self, fields_list):
        res = super(PurchaseRequisitionWizard, self).default_get(fields_list)
        active_id = self.env.context.get('active_id')
        if active_id:
            requisition = self.env['brac.purchase.requisition'].browse(active_id)
            if requisition:
                res.update({
                    'requisition_id': requisition.id,
                })
                lines = [(0, 0, {
                    'requisition_id': line.requisition_id,
                    'product_id': line.product_id.id,
                    'product_uom_qty': line.product_uom_qty,
                    'subtotal': line.subtotal,
                }) for line in requisition.line_ids]
                res.update({
                    'line_ids': lines,
                })
        return res