from datetime import date
from odoo import models, fields, api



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
    contract_id = fields.Many2one('hr.contract', string='Contract')
    driver_joining_date = fields.Date(
        string="Joining Date",
        related='contract_id.date_start',
        store=True
    )
    contract_end_date = fields.Date(
        string="Contract End Date",
        related='contract_id.date_end',
        store=True
    )
    service_duration = fields.Float(
        string="Service Length (Years)",
        compute="_compute_service_duration",
        store=True
    )

    @api.depends('driver_joining_date', 'contract_end_date')
    def _compute_service_duration(self):
        today = date.today()
        for rec in self:
            if rec.driver_joining_date:
                end_date = rec.contract_end_date or today
                if end_date > today:
                    end_date = today
                delta = end_date - rec.driver_joining_date
                rec.service_duration = round(delta.days / 365.0, 2)
            else:
                rec.service_duration = 0.0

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