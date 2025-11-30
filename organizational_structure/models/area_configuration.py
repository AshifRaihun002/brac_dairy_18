from odoo import models, fields, api, _
from odoo.exceptions import UserError


class ResCompany(models.Model):
    _inherit = 'res.company'
    _rec_names_search = ['name', 'cc_code']

    is_head_office = fields.Boolean(string="Is Head Office", help="Is this company a head office")
    is_chilling_center = fields.Boolean(string="Is Chilling Center", help="Is this company a chilling center")
    is_factory = fields.Boolean(string="Is Factory", help="Is this company a factory")
    area_ids = fields.One2many('area.area', 'company_id', string="Areas")
    region_ids = fields.One2many('region.region', 'company_id', string="Regions")
    area_count = fields.Integer(string="Area Count", compute="_compute_area_count", store=True)
    region_count = fields.Integer(string="Region Count", compute="_compute_region_count", store=True)
    cc_code = fields.Char(string="Chilling Center Code", help="Chilling Center Code")
    area_id = fields.Many2one('area.area', string="Area")
    region_id = fields.Many2one('region.region', string="Region", related='area_id.region_id', store=True)
    collection_point_ids = fields.One2many('stock.warehouse', 'company_id', string="Collection Points")
    collection_point_count = fields.Integer(string="Collection Point Count", compute="_compute_collection_point_count", store=True)

    @api.depends('collection_point_ids.is_collection_point')
    def _compute_collection_point_count(self):
        for record in self:
            if record.collection_point_ids:
                collection_points = record.collection_point_ids.filtered(lambda x: x.is_collection_point)
                record.collection_point_count = len(collection_points)
            else:
                record.collection_point_count = 0

    def action_view_collection_point(self):
        self.ensure_one()
        return {
            'name': 'Collection Points',
            'type': 'ir.actions.act_window',
            'view_mode': 'list,form',
            'res_model': 'stock.warehouse',
            'domain': [('company_id', '=', self.id), ('is_collection_point', '=', True)],
            'context': {'create': False, 'edit': False, 'delete': False},
        }

    @api.constrains('is_chilling_center', 'cc_code')
    def _check_cc_code_required_unique(self):
        for rec in self:
            if rec.is_chilling_center:
                if not rec.cc_code:
                    raise UserError("Chilling Center Code is required for Chilling Center!")

                duplicate = self.sudo().search([
                    ('id', '!=', rec.id),
                    ('is_chilling_center', '=', True),
                    ('cc_code', '=', rec.cc_code)
                ], limit=1)
                if duplicate:
                    raise UserError(
                        "Chilling Center Code '%s' is already used by another chilling center!" % rec.cc_code
                    )

    @api.depends('area_ids')
    def _compute_area_count(self):
        for record in self:
            record.area_count = len(record.area_ids) if record.area_ids else 0

    @api.depends('region_ids')
    def _compute_region_count(self):
        for record in self:
            record.region_count = len(record.region_ids) if record.region_ids else 0

    def action_view_region(self):
        self.ensure_one()
        return {
            'name': 'Regions',
            'type': 'ir.actions.act_window',
            'view_mode': 'list,form',
            'res_model': 'region.region',
            'domain': [('company_id', '=', self.id)],
            'context': {'create': False, 'edit': False, 'delete': False},
        }

    def action_view_area(self):
        self.ensure_one()
        return {
            'name': 'Areas',
            'type': 'ir.actions.act_window',
            'view_mode': 'list,form',
            'res_model': 'area.area',
            'domain': [('company_id', '=', self.id)],
            'context': {'create': False, 'edit': False, 'delete': False},
        }


class RegionRegion(models.Model):
    _name = 'region.region'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'image.mixin']
    _description = 'Region of Chilling Center'

    name = fields.Char(string='Region Name', required=True, tracking=True, help="Name of the Region", copy=False)
    company_id = fields.Many2one('res.company', string="Head Office", required=True)
    area_ids = fields.One2many('area.area', 'region_id', string="Areas")
    area_count = fields.Integer(string="Area Count", compute="_compute_area_count", store=True)

    _sql_constraints = [
        ('unique_region_name', 'unique(name)',
         'Region name must be unique!')
    ]

    @api.depends('area_ids')
    def _compute_area_count(self):
        for record in self:
            record.area_count = len(record.area_ids) if record.area_ids else 0

    def action_view_area(self):
        self.ensure_one()
        return {
            'name': 'Areas',
            'type': 'ir.actions.act_window',
            'view_mode': 'list,form',
            'res_model': 'area.area',
            'domain': [('region_id', '=', self.id)],
            'context': {'create': False, 'edit': False, 'delete': False},
        }

    def unlink(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_('You are not allowed to delete!'))
        return super().unlink()


class AreaArea(models.Model):
    _name = 'area.area'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'image.mixin']
    _description = 'Area of Chilling Center'

    name = fields.Char(string='Area Name', required=True, tracking=True, help="Name of the Area", copy=False)
    company_id = fields.Many2one('res.company', string="Head Office", required=True)
    region_id = fields.Many2one('region.region', string="Region", required=True)
    chilling_center_ids = fields.One2many('res.company', 'area_id', string="Chilling Centers")
    cc_count = fields.Integer(string="Chilling Center Count", compute="_compute_cc_count", store=True)

    _sql_constraints = [
        ('unique_area_name', 'unique(name)',
         'Area name must be unique!')
    ]

    @api.depends('chilling_center_ids')
    def _compute_cc_count(self):
        for record in self:
            record.cc_count = len(record.chilling_center_ids) if record.chilling_center_ids else 0

    def action_view_cc(self):
        self.ensure_one()
        return {
            'name': 'Chilling Centers',
            'type': 'ir.actions.act_window',
            'view_mode': 'list,form',
            'res_model': 'res.company',
            'domain': [('area_id', '=', self.id), ('is_chilling_center', '=', True)],
            'context': {'create': False, 'edit': False, 'delete': False},
        }

    def unlink(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_('You are not allowed to delete!'))
        return super().unlink()


class StockWarehouse(models.Model):
    _inherit = 'stock.warehouse'

    is_collection_point = fields.Boolean(string="Is Collection Point", help="Is this warehouse a collection point")
    area_id = fields.Many2one('area.area', string="Area")
    region_id = fields.Many2one('region.region', related='area_id.region_id', store=True, string="Region")
    is_main_collection_point = fields.Boolean(string="Is Main Collection Point",
                                              help="Is this warehouse a main collection point")
