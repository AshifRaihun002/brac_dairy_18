from odoo import models, fields

class ResPartner(models.Model):
    _inherit = "res.partner"

    is_farmer = fields.Boolean("Is Farmer")
    is_society_manager = fields.Boolean("Is Society Manager")

    village = fields.Char("Village", required=True)
    post_office_id = fields.Many2one("res.post.office", string="Post Office", required=True)
    upazila_id = fields.Many2one("res.upazila", string="Upazila", required=True)
    district_id = fields.Many2one("res.district", string="District", required=True)
    nationality = fields.Char("Nationality", required=True)
    company_id = fields.Many2one("res.company", string="Chilling Center", required=True)
    mobile = fields.Char("Mobile", required=True)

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
    payment_ids = fields.One2many("farmer.payment", "farmer_id", string="Payment Information")


class FarmerCattle(models.Model):
    _name = "farmer.cattle"
    _description = "Farmer Cattle"

    farmer_id = fields.Many2one("res.partner", string="Farmer")
    breed = fields.Char("Breed")
    count = fields.Integer("Number of Cattle")
    daily_milk_production = fields.Float("Daily Milk Production")


class FarmerPayment(models.Model):
    _name = "farmer.payment"
    _description = "Farmer Payment"

    farmer_id = fields.Many2one("res.partner", string="Farmer")
    payment_type = fields.Selection([
        ('bank', 'Bank'),
        ('bkash', 'Bkash')
    ], required=True)

    account_holder_name = fields.Char()
    bank_name = fields.Char()
    account_no = fields.Char()
    routing_no = fields.Char()
    branch_name = fields.Char()

    bkash_account_number = fields.Char()
    bkash_account_holder_name = fields.Char()
