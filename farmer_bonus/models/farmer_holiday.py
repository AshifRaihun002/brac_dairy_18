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
    name = fields.Char(string='Description', required=True, tracking=True, 
                       )
    
    # State Management
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
    ], string='Status', default='draft', tracking=True, readonly=True)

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

    # State Management Methods
    def action_confirm(self):
        """Confirm the holiday"""
        for record in self:
            if record.state != 'draft':
                raise ValidationError(_("Only draft holidays can be confirmed."))
            record.write({'state': 'confirm'})
            record.message_post(body=_("Holiday confirmed."))

    def action_reset_to_draft(self):
        """Reset holiday to draft state - restricted to base users"""
        if not self.env.user.has_group('base.group_user'):
            raise ValidationError(_("Only users with base access can reset holidays to draft."))
        
        for record in self:
            if record.state != 'confirm':
                raise ValidationError(_("Only confirmed holidays can be reset to draft."))
            record.write({'state': 'draft'})
            record.message_post(body=_("Holiday reset to draft."))

    @api.constrains('date_from', 'date_to', 'state')
    def _check_confirmed_holiday_dates(self):
        """Additional validation for confirmed holidays"""
        for holiday in self:
            if holiday.state == 'confirm':
                if not holiday.date_from or not holiday.date_to:
                    raise ValidationError(_("Confirmed holidays must have both start and end dates."))
                if holiday.number_of_days <= 0:
                    raise ValidationError(_("Confirmed holidays must have a positive duration."))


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

class MilkCollection(models.Model):
    _inherit = 'milk.collection'

    @api.constrains('date')
    def _check_date(self):
        for record in self:
            if record.date:
                holiday = self.env['farmer.holiday'].sudo().search([
                    ('state', '=', 'confirm'),
                    ('date_from', '<=', record.date),
                    ('date_to', '>=', record.date),
                ], limit=1)

                if holiday:
                    raise ValidationError(_(
                        "Milk collection on %s is not allowed because it falls within a holiday (%s)!"
                    ) % (record.date.strftime('%d-%m-%Y'), holiday.name))


