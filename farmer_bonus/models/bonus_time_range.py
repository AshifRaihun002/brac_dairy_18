# -*- coding: utf-8 -*-

from datetime import datetime

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class BonusTimeRange(models.Model):
    """Model to define time ranges for bonus generation (typically 3 months periods)"""
    _name = 'bonus.time.range'
    _description = 'Bonus Time Range'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start desc'

    # Basic Information
    name = fields.Char(string='Period Name', required=True, tracking=True,
                      help="Name for this bonus period (e.g., 'Q1 2024', 'Jan-Mar 2024')")

    # Date Range
    date_start = fields.Date(string='Start Date', required=True, tracking=True)
    date_end = fields.Date(string='End Date', required=True, tracking=True)
    
    # Duration Information
    duration_days = fields.Integer(string='Duration (Days)', compute='_compute_duration', store=True)
    duration_months = fields.Float(string='Duration (Months)', compute='_compute_duration', store=True)

    

    # Notes and Description
    description = fields.Text(string='Description')
    internal_notes = fields.Text(string='Internal Notes')
    
    company_id = fields.Many2one('res.company', string='Chilling Center',
                                default=lambda self: self.env.company, tracking=True)
    
    purpose = fields.Selection(
        [('bonus', 'Bonus Payout')],
        string='Purpose',
        required=True,
        default='bonus',
        tracking=True,
    )
    
    # Active flag
    active = fields.Boolean(string='Active', default=True)
    
    # Related bonus lines (if you have a bonus detail model)

    @api.depends('name', 'date_start', 'date_end')
    def _compute_display_name(self):
        """Compute display name for the period"""
        for record in self:
            if record.date_start and record.date_end:
                start_str = record.date_start.strftime('%b %Y')
                end_str = record.date_end.strftime('%b %Y')
                if start_str == end_str:
                    date_part = start_str
                else:
                    date_part = f"{start_str} - {end_str}"
                record.display_name = f"{record.name or 'Bonus Period'} ({date_part})"
            else:
                record.display_name = record.name or 'Bonus Period'

    @api.depends('date_start', 'date_end')
    def _compute_duration(self):
        """Compute duration in days and months"""
        for record in self:
            if record.date_start and record.date_end:
                delta = record.date_end - record.date_start
                record.duration_days = delta.days + 1
                
                # Calculate months more accurately
                # For complete months (e.g., Sep 1 - Nov 30), this should return exactly 3.0
                start_date = record.date_start
                end_date = record.date_end

                # Add 1 day to end_date for inclusive calculation
                end_date_inclusive = end_date + relativedelta(days=1)
                rdelta = relativedelta(end_date_inclusive, start_date)

                # Calculate total months including partial months
                total_months = rdelta.years * 12 + rdelta.months

                # Add fractional month only if there are remaining days
                if rdelta.days > 0:
                    # Use actual days in the current month for accuracy
                    days_in_month = (start_date.replace(day=1) + relativedelta(months=total_months+1, days=-1)).day
                    total_months += rdelta.days / days_in_month

                record.duration_months = round(total_months, 2)
            else:
                record.duration_days = 0
                record.duration_months = 0



    @api.constrains('date_start', 'date_end')
    def _check_date_consistency(self):
        """Validate date consistency"""
        for record in self:
            if record.date_start and record.date_end:
                if record.date_end < record.date_start:
                    raise ValidationError(_("End date cannot be earlier than start date."))
                
                # Check for typical 3-month period (warn if significantly different)
                duration = record.duration_days
                if duration < 80 or duration > 110:  # roughly 3 months ± some flexibility
                    # This is just a warning, not a hard constraint
                    pass
    # todo: if overlapping checking required
    # @api.constrains('date_start', 'date_end')
    # def _check_overlapping_periods(self):
    #     """Check for overlapping active periods"""
    #     for record in self:
    #         if record.state in ('active', 'processing'):
    #             overlapping = self.search([
    #                 ('id', '!=', record.id),
    #                 ('company_id', '=', record.company_id.id),
    #                 '|', '|',
    #                 '&', ('date_start', '<=', record.date_start), ('date_end', '>=', record.date_start),
    #                 '&', ('date_start', '<=', record.date_end), ('date_end', '>=', record.date_end),
    #                 '&', ('date_start', '>=', record.date_start), ('date_end', '<=', record.date_end),
    #             ])
    #
    #             if overlapping:
    #                 raise ValidationError(_(
    #                     "There is already an active bonus period overlapping with this date range: %s"
    #                 ) % overlapping[0].display_name)
    @api.model
    def create_quarterly_periods(self, year):
        """Helper method to create quarterly periods for a given year"""
        quarters = [
            {'name': f'Q1 {year}', 'start': (year, 1, 1), 'end': (year, 3, 31)},
            {'name': f'Q2 {year}', 'start': (year, 4, 1), 'end': (year, 6, 30)},
            {'name': f'Q3 {year}', 'start': (year, 7, 1), 'end': (year, 9, 30)},
            {'name': f'Q4 {year}', 'start': (year, 10, 1), 'end': (year, 12, 31)},
        ]
        
        created_periods = []
        for quarter in quarters:
            period = self.create({
                'name': quarter['name'],
                'date_start': datetime(*quarter['start']).date(),
                'date_end': datetime(*quarter['end']).date(),
                'description': f'Quarterly bonus period for {quarter["name"]}'
            })
            created_periods.append(period)
        
        return created_periods

    @api.model
    def get_current_active_period(self):
        """Get the currently active bonus period"""
        today = fields.Date.context_today(self)
        return self.search([
            ('date_start', '<=', today),
            ('date_end', '>=', today)
        ], limit=1)

    # def name_get(self):
    #     """Custom name display"""
    #     result = []
    #     for record in self:
    #         result.append((record.id, record.display_name))
    #     return result
