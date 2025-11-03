from datetime import date
from odoo import models, fields, api
# models/hr_employee.py
from email.policy import default

from odoo import models, fields, api, _
from dateutil.relativedelta import relativedelta
from datetime import date


class HrEmployee(models.Model):
    _inherit = 'hr.employee'
    _rec_names_search = ['driver_id', 'name', 'pin_no']

    # --- Fields from your original model ---
    driver_id = fields.Char(string='Driver ID', default='New')
    party_code = fields.Char(string='Party Code')
    party_father_name = fields.Char(string="Father's Name")  # Matched from your list
    is_driver_helper = fields.Boolean(string='Is Driver/Helper',
                                      help="Check this if the employee is a driver or a helper.")

    driver_designation = fields.Selection([
        ('driver', 'Driver'),
        ('helper', 'Helper'),
        ('other', 'Other'),
    ], string='Driver Designation')

    contact_information = fields.Char(string='Contact Information')  # Can be used for primary contact
    branch_name = fields.Char(string="Branch", tracking=True)
    bank_name = fields.Many2one('res.bank', string='Bank Name')
    branch_id = fields.Many2one('branch.configuration', string="Branch", tracking=True)
    routing_number = fields.Char(string="Routing Number", tracking=True, related='branch_id.routing_number', store=True)
    bank_account_no = fields.Char(string='Bank Account No')
    is_causal = fields.Boolean(string='Is Causal', default=False, compute='_compute_is_causal')

    @api.depends('driver_designation')
    def _compute_is_causal(self):
        for record in self:
            if record.driver_designation == 'helper':
                record.is_causal = True
            else:
                record.is_causal = False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('driver_id', 'New') == 'New':
                designation = vals.get('driver_designation')
                if designation == 'driver':
                    # Use the driver sequence
                    vals['driver_id'] = self.env['ir.sequence'].next_by_code('hr.employee.driver.sequence') or _('New')
                elif designation == 'helper':
                    # Use the helper sequence
                    vals['driver_id'] = self.env['ir.sequence'].next_by_code('hr.employee.helper.sequence') or _('New')
                else:
                    # company = self.env['res.company'].sudo().browse(vals.get('company_id')) or self.env.company
                    # prefix = ''.join(word[0] for word in company.name.split() if word).upper()
                    # seq = self.env['ir.sequence'].next_by_code('hr.employee.seq') or '00001'
                    # vals['driver_id'] = f"EMP-{prefix}-{seq}"
                    vals['driver_id'] = self.env['ir.sequence'].next_by_code('hr.employee.seq') or _('New')
        return super().create(vals_list)

    driver_status = fields.Selection([
        ('available', 'Available'),
        ('in_trip', 'In Trip'),
        ('on_leave', 'On Leave'),
        ('inactive', 'Inactive'),
    ], string='Driver Status', default='available')

    # --- Identification and License ---
    identification_type = fields.Selection([
        ('nid', 'National ID'),
        ('driving_license', 'Driving License'),
        ('passport', 'Passport'),
    ], string='Identification Type', default='driving_license')
    identification_no = fields.Char(string='Identification No.')  # Corresponds to 'Lisence No'
    issue_date = fields.Date(string='License Issue Date')  # Corresponds to '1st Issue Date'
    expiry_date = fields.Date(string='License Expiry Date')
    license_category = fields.Char(string='License Category / Type')  # Corresponds to 'L-Type'

    # --- New fields from your list ---
    pin_no = fields.Char(string='PIN#')
    nickname = fields.Char(string='Nick Name')
    join_date = fields.Date(string='Joining Date')
    joining_place = fields.Char(string='Place of Joining')

    # Computed field for Service Length
    service_length = fields.Float(string='Service Length (Years)', compute='_compute_service_length', store=True)

    # Computed field for Age
    # Note: Odoo has a standard 'birthday' field for Date of Birth (DoB)
    age = fields.Integer(string="Age", compute='_compute_age', store=True)

    # Note: Odoo has a standard 'marital' field for Marital Status

    # Structured Address
    address_village = fields.Char(string='Village')
    address_post_office = fields.Char(string='Post Office')
    address_upzilla = fields.Char(string='Upzilla/PS')
    address_district = fields.Char(string='District')

    # Educational Information
    edu_class = fields.Char(string='Class/Degree')
    edu_board = fields.Char(string='Board/University')
    edu_year = fields.Char(string='Year of Passing')
    edu_result = fields.Char(string='Result')

    # Salary and Other Info
    # Note: Salary is best managed via the HR Contracts module in Odoo. This is a simplified field.
    basic_salary = fields.Float(string='Salary')

    # Contact Information
    alternate_contact_no = fields.Char(string='Alternate Contact No.')
    home_phone_no = fields.Char(string='Home Phone No.')

    # Other Details
    blood_group = fields.Selection([
        ('A+', 'A+'), ('A-', 'A-'),
        ('B+', 'B+'), ('B-', 'B-'),
        ('O+', 'O+'), ('O-', 'O-'),
        ('AB+', 'AB+'), ('AB-', 'AB-'),
    ], string='Blood Group')

    capability = fields.Char(string='Capability')
    working_field = fields.Char(string='Working Field')
    training_history = fields.Text(string='Training History')

    training_start_date = fields.Date(string='Training Start Date')
    training_end_date = fields.Date(string='Training End Date')

    interview_status = fields.Selection([
        ('pending', 'Pending'),
        ('passed', 'Passed'),
        ('failed', 'Failed'),
    ], string='Interview Status')

    remarks = fields.Text(string='Remarks / Comments')

    # --- Compute Methods ---
    @api.depends('name', 'pin_no', 'driver_id')
    def _compute_display_name(self):
        for record in self:
            name_parts = [record.name or '']
            if record.pin_no:
                name_parts.append(f"({record.pin_no})")
            if record.driver_id and record.driver_id!='New':
                name_parts.append(f"({record.driver_id})")
            record.display_name = ' '.join(name_parts)

    @api.depends('join_date')
    def _compute_service_length(self):
        """Calculates the service length in years based on the join date."""
        for employee in self:
            if employee.join_date:
                today = date.today()
                delta = relativedelta(today, employee.join_date)
                employee.service_length = delta.years + (delta.months / 12) + (delta.days / 365.25)
            else:
                employee.service_length = 0.0

    @api.depends('birthday')
    def _compute_age(self):
        """Calculates age based on the birthday."""
        for employee in self:
            if employee.birthday:
                today = date.today()
                employee.age = today.year - employee.birthday.year - (
                        (today.month, today.day) < (employee.birthday.month, employee.birthday.day))
            else:
                employee.age = 0
