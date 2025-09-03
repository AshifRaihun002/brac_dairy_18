from odoo import models, fields, api, _
from odoo.exceptions import UserError


class BranchConfiguration(models.Model):
    _name = 'branch.configuration'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'image.mixin']
    _description = 'Branch Configuration'

    name = fields.Char(string='Branch Name', required=True)
    routing_number = fields.Char(string='Routing Number', tracking=True)
    bank_id = fields.Many2one('res.bank', string='Bank')

    def unlink(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_('You are not allowed to delete!'))
        return super().unlink()

