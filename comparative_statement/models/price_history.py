from odoo import api, fields, models, _


# class PriceHistory(models.Model):
#     _name = 'price.history'
#     _description = _('Price History')
#
#     user_id = fields.Many2one(
#         'res.users', _('Action Taken By'), default=lambda self: self.env.user
#     )

class LCPaymentTerm(models.Model):
    _name = 'lc.payment.term'
    _description = 'LC Payment Term'
    _order = 'name'

    name = fields.Char(
        string='LC Payment Term',
        required=False,
        readonly=False,
        copy=False,
        default='New'
    )
    display_name = fields.Char(
        string='Display Name',
        compute='_compute_display_name',
        store=True,
        index=True
    )

    type = fields.Selection([
        ('sight', 'Sight LC'),
        ('usance', 'Usance LC'),
        ('deferred', 'Deferred LC'),
        ('transferable', 'Transferable LC'),
        ('standby', 'Standby LC'),
        ('revocable', 'Revocable LC'),
        ('irrevocable', 'Irrevocable LC'),
    ], string="LC Type", required=True, default='irrevocable')

    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        required=True,
    )

    lc_duration_days = fields.Integer(string="Duration (Days)")

    description = fields.Text(string='Description')

    @api.depends('name', 'type')
    def _compute_display_name(self):
        for record in self:
            if record.name and record.type:
                record.display_name = f"{record.name}({record.type})"
            elif record.name:
                record.display_name = record.name
            else:
                record.display_name = False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('lc.payment.term') or 'New'
        return super(LCPaymentTerm, self).create(vals_list)