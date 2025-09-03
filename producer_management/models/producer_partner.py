from odoo import models, fields

class ResPartner(models.Model):
    _inherit = "res.partner"

    is_farmer = fields.Boolean("Is Farmer")
    is_society_manager = fields.Boolean("Is Society Manager")

    village = fields.Char("Village")
    nationality = fields.Char("Nationality")

    father_husband_name = fields.Char("Father / Husband Name")
    gender = fields.Selection([
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    ], string="Gender")
    marital_status = fields.Selection([
        ('single', 'Single'),
        ('married', 'Married'),
        ('widowed', 'Widowed'),
        ('divorced', 'Divorced')
    ], string="Marital Status")
    nid = fields.Char("NID")

    cattle_ids = fields.One2many("farmer.cattle", "farmer_id", string="Cattle Information")


class FarmerCattle(models.Model):
    _name = "farmer.cattle"
    _description = "Farmer Cattle"

    farmer_id = fields.Many2one("res.partner", string="Farmer")
    breed = fields.Char("Breed")
    count = fields.Integer("Number of Cattle")
    daily_milk_production = fields.Float("Daily Milk Production")
