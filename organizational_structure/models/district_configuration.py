from odoo import models, fields, api, _
from odoo.exceptions import UserError


class Division(models.Model):
    _name = 'misl.division'
    _description = 'Division configuration'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'image.mixin']

    name = fields.Char(string="Division Name", required=True, tracking=True)

    def unlink(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_('You are not allowed to delete!'))
        return super().unlink()


class District(models.Model):
    _name = 'misl.district'
    _description = 'District configuration'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'image.mixin']

    name = fields.Char(string="District Name", required=True, tracking=True)
    division_id = fields.Many2one('misl.division', string="Division", required=True, tracking=True)

    def unlink(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_('You are not allowed to delete!'))
        return super().unlink()


class Upazila(models.Model):
    _name = 'misl.upazila'
    _description = 'Upazila configuration'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'image.mixin']

    name = fields.Char(string="Upazila Name", required=True, tracking=True)
    district_id = fields.Many2one('misl.district', string="District", required=True, tracking=True)
    division_id = fields.Many2one('misl.division', string="Division", tracking=True)

    @api.depends('name', 'district_id.name')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.name or ''} - ({rec.district_id.name or ''})"

    @api.onchange('district_id')
    def _onchange_district(self):
        for rec in self:
            rec.division_id = rec.district_id.division_id if rec.district_id and rec.district_id.division_id else False

    def unlink(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_('You are not allowed to delete!'))
        return super().unlink()

