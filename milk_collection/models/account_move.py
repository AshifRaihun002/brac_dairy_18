from odoo import models, fields, api, _


class AccountMove(models.Model):
    _inherit = 'account.move'

    milk_collection_id = fields.Many2one('milk.collection', 'Milk Collection')


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    milk_collection_line_id = fields.Many2one('milk.collection.line', 'Milk Collection Line')
    milk_collection_id = fields.Many2one('milk.collection', 'Milk Collection')
