from odoo import models, fields
from odoo import models, fields



class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    party_code = fields.Char(string='Party Code')
    party_father_name = fields.Char(string='Party Father name')
    is_driver_helper = fields.Boolean(string='Is Driver/Helper')
    driver_designation = fields.Selection([
        ('driver', 'Driver'),
        ('helper', 'Helper'),
        ('other', 'Other'),
    ], string='Driver Designation')
    address = fields.Text(string='Address')
    contact_information = fields.Char(string='Contact Information')
    bank_name = fields.Many2one('res.bank', string='Bank Name')
    branch_name = fields.Char(string='Branch Name')
    bank_account_no = fields.Char(string='Bank Account No')

    identification_type = fields.Selection([
        ('nid', 'National ID'),
        ('driving_license', 'Driving License'),
        ('passport', 'Passport'),
    ], string='Identification Type', default='driving_license')
    identification_no = fields.Char(string='Identification No.')
    issue_date = fields.Date(string='Issue Date')
    expiry_date = fields.Date(string='Expiry Date')

    license_category = fields.Char(string='License Category')

    driver_status = fields.Selection([
        ('available', 'Available'),
        ('in_trip', 'In Trip'),
        ('on_leave', 'On Leave'),
        ('inactive', 'Inactive'),
    ], string='Driver Status', default='available')