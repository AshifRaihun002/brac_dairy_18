from odoo import models, fields
from odoo import models, fields


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # 司机标识
    is_driver = fields.Boolean(string='Is Driver', help='Check if this partner is a driver')
    is_helper = fields.Boolean(string='Is Helper', help='Check if this partner is a helper')

    # 司机相关字段
    party_code = fields.Char(string='Party Code', help='Unique internal identifier for the driver')
    party_father_name = fields.Char(string='Father Name')
    designation = fields.Selection([
        ('driver', 'Driver'),
        ('helper', 'Helper'),
    ], string='Designation')

    # 驾照信息
    license_no = fields.Char(string='License Number')
    license_category = fields.Char(string='License Category')
    license_issue_date = fields.Date(string='License Issue Date')
    license_expiry_date = fields.Date(string='License Expiry Date')

    # 银行信息
    bank_name = fields.Many2one('res.bank', string='Bank Name')
    branch_name = fields.Char(string='Branch Name')
    bank_account_no = fields.Char(string='Bank Account No')

    identification_type = fields.Selection([
        ('nid', 'National ID'),
        ('driving_license', 'Driving License'),
        ('passport', 'Passport'),
    ], string='Identification Type', default='driving_license')
    identification_no = fields.Char(string='Identification No', required=True)
    issue_date = fields.Date(string='Issue Date')
    expiry_date = fields.Date(string='Expiry Date', required=True)

    driver_status = fields.Selection([
        ('available', 'Available'),
        ('in_trip', 'In Trip'),
        ('on_leave', 'On Leave'),
        ('inactive', 'Inactive'),
    ], string='Driver Status', default='available')

# class HrEmployee(models.Model):
#     _inherit = 'hr.employee'
#
#     party_code = fields.Char(string='Party Code', required=True)
#     party_father_name = fields.Char(string='Party Father name')
#     designation = fields.Selection([
#         ('driver', 'Driver'),
#         ('helper', 'Helper'),
#         ('other', 'Other'),
#     ], string='Designation', required=True)
#     address = fields.Text(string='Address', required=True)
#     contact_information = fields.Char(string='Contact Information', required=True)
#     bank_name = fields.Many2one('res.bank', string='Bank Name', required=True)
#     branch_name = fields.Char(string='Branch Name', required=True)
#     bank_account_no = fields.Char(string='Bank Account No', required=True)
#
#     identification_type = fields.Selection([
#         ('nid', 'National ID'),
#         ('driving_license', 'Driving License'),
#         ('passport', 'Passport'),
#     ], string='Identification Type', default='driving_license')
#     identification_no = fields.Char(string='Identification No', required=True)
#     issue_date = fields.Date(string='Issue Date')
#     expiry_date = fields.Date(string='Expiry Date', required=True)
#
#     license_category = fields.Char(string='License Category')
#
#     driver_status = fields.Selection([
#         ('available', 'Available'),
#         ('in_trip', 'In Trip'),
#         ('on_leave', 'On Leave'),
#         ('inactive', 'Inactive'),
#     ], string='Driver Status', default='available')