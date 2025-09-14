from odoo import api, fields, models, _


class PriceHistory(models.Model):
    _name = 'price.history'
    _description = _('Price History')

    user_id = fields.Many2one(
        'res.users', _('Action Taken By'), default=lambda self: self.env.user
    )

