# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from datetime import datetime, timedelta, time
import pytz

class FarmerHoliday(models.Model):
    """Farmer Holiday Management - Similar to HR Holidays"""
    _name = 'farmer.holiday'
    _description = 'Farmer Holiday'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_from desc'

    # Basic Information
    name = fields.Char(string='Description', required=True, tracking=True)

    @api.model
    def _default_date_from(self):
        """Return UTC string for midnight in the user's timezone (so it displays as 00:00 in the user's tz)."""
        user_tz = pytz.timezone(self.env.user.tz or 'UTC')
        today = fields.Date.context_today(self)
        # create a localized midnight in user's timezone
        dt_local = user_tz.localize(datetime(today.year, today.month, today.day, 0, 0, 0))
        # convert to UTC and return a naive UTC datetime string (Odoo stores datetimes in UTC)
        dt_utc = dt_local.astimezone(pytz.UTC).replace(tzinfo=None)
        return fields.Datetime.to_string(dt_utc)


    date_from = fields.Datetime(
        string='Start Date', required=True, tracking=True,
    )
    date_to = fields.Datetime(
        string='End Date', required=True, tracking=True,
    )

    
    # Duration Calculation
    number_of_days = fields.Float(string='Number of Days', compute='_compute_number_of_days',
                                 store=True, readonly=True)

    

    # Additional Information
    reason = fields.Text(string='Reason for Holiday')
    notes = fields.Text(string='Internal Notes')
    

    # Company and active
    company_id = fields.Many2one('res.company', string='Company',
                                default=lambda self: self.env.company)
    active = fields.Boolean(string='Active', default=True)

    @api.depends('date_from', 'date_to')
    def _compute_number_of_days(self):
        """Compute the number of days for the holiday"""
        for holiday in self:
            if holiday.date_from and holiday.date_to:
                if holiday.date_to < holiday.date_from:
                    holiday.number_of_days = 0
                else:
                    # Calculate business days (excluding weekends)
                    delta = holiday.date_to - holiday.date_from
                    holiday.number_of_days = delta.days + 1
            else:
                holiday.number_of_days = 0


    @api.constrains('date_from', 'date_to')
    def _check_date_consistency(self):
        """Validate date consistency"""
        for holiday in self:
            if holiday.date_from and holiday.date_to:
                if holiday.date_to < holiday.date_from:
                    raise ValidationError(_("End date cannot be earlier than start date."))



    # def name_get(self):
    #     """Custom name display"""
    #     result = []
    #     for holiday in self:
    #         name = "%s - %s (%s days)" % (
    #             holiday.farmer_id.name or '',
    #             holiday.holiday_type_id.name or '',
    #             holiday.number_of_days
    #         )
    #         result.append((holiday.id, name))
    #     return result