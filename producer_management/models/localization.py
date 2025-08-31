from odoo import models, fields, api

class ResDistrict(models.Model):
    _name = "res.district"
    _description = "District"
    _order = "name"

    name = fields.Char(required=True)

class ResUpazila(models.Model):
    _name = "res.upazila"
    _description = "Upazila"
    _order = "name"

    name = fields.Char(required=True)
    district_id = fields.Many2one("res.district", string="District", required=True)



class ResPostOffice(models.Model):
    _name = "res.post.office"
    _description = "Post Office"
    _order = "name"

    name = fields.Char(required=True)
    upazila_id = fields.Many2one("res.upazila", string="Upazila", required=True)
    district_id = fields.Many2one('res.district', string="District", compute='_compute_district', store=True)

    @api.depends('upazila_id')
    def _compute_district(self):
        for record in self:
            record.district_id = record.upazila_id.district_id if record.upazila_id else False


class ResArea(models.Model):
    _name = "res.area"
    _description = "Area"
    _order = "name"

    name = fields.Char(required=True)