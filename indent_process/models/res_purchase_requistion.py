from odoo import models, fields, api


class ResPurchaseRequisition(models.Model):
    _inherit = 'brac.purchase.requisition'

    indent_id = fields.Many2one('indent.process', string='Indent Reference', tracking=True)

