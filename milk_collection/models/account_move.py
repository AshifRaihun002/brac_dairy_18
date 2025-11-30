from odoo import models, fields, api, _


class AccountMove(models.Model):
    _inherit = 'account.move'

    milk_collection_id = fields.Many2one('milk.collection', 'Milk Collection')
    milk_collection_line_id = fields.Many2one('milk.collection.line', 'Milk Collection Line')
    is_collection_bill = fields.Boolean('Is Collection Bill', default=False)
    is_collection_bonus = fields.Boolean('Is Collection Bonus', default=False)
    is_collection_incentive = fields.Boolean('Is Collection Incentive', default=False)


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    milk_collection_line_id = fields.Many2one('milk.collection.line', 'Milk Collection Line')
    milk_collection_id = fields.Many2one('milk.collection', 'Milk Collection')
