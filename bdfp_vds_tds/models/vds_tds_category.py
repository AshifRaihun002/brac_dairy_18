from odoo import models, fields, api, _


class VdsTdsCategory(models.Model):
    _name = 'vds.tds.category'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'VDS TDS Category'

    name = fields.Char(string='Name', required=True, copy=False, tracking=True)
    code = fields.Char(string='Code', required=True, copy=False, tracking=True)
    account_id = fields.Many2one('account.account', string='Mapping Account', tracking=True)
    percentage = fields.Float(string='Percentage (%)', required=True, default=0, tracking=True)
    account_tax_id = fields.Many2one('account.tax', string='Tax (Including)', tracking=True)
    excluding_account_tax_id = fields.Many2one('account.tax', string='Tax (Excluding)', tracking=True)
    active = fields.Boolean(string='Active', default=True, tracking=True)
    type = fields.Selection([('vds', 'VDS'), ('tds', 'TDS')], tracking=True, string='Type')
    rebate_account_tax_id = fields.Many2one('account.tax', string='Tax (Including - Rebate)', tracking=True)
    rebate_excluding_account_tax_id = fields.Many2one('account.tax', string='Tax (Excluding - Rebate)', tracking=True)


    @api.depends('name', 'code')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.name or ''} - {rec.code or ''}"

