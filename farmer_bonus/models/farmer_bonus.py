# -*- coding: utf-8 -*-

from odoo import api, fields, models
from datetime import datetime, timedelta


class FarmerBonus(models.Model):
    _name = 'farmer.bonus'
    _description = 'Farmer Bonus'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Name', required=True, default='New', readonly=True)
    sequence = fields.Char(string='Sequence', required=True, default='New', readonly=True, copy=False)
    farmer_id = fields.Many2one('res.partner', string='Farmer', required=True,
                                domain=[('is_farmer', '=', True), ('active_status', '=', 'active')])
    description = fields.Text(string='Description')
    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(string='End Date', required=True)
    bonus_amount = fields.Float(string='Bonus Amount', required=True)
    payment_date = fields.Date(string='Payment Date')
    chilling_center_id = fields.Many2one('res.company', string='Chilling Center', required=True,
                                    default=lambda self: self.env.company)

    # Smart button field
    milk_collection_count = fields.Integer(string='Milk Collections', compute='_compute_milk_collection_count')
    holiday_count = fields.Integer(string='Holidays', compute='_compute_holiday_count')
    unpaid_dues_amount = fields.Float(string='Unpaid Dues Amount', compute='_compute_unpaid_dues_amount')

    active = fields.Boolean(string='Active', default=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('done', 'Done')
    ], string='State', default='draft', tracking=True)

    # bonus calculations
    total_milk_collected = fields.Float(string='Total Milk Collected', compute='_compute_total_milk_collected')
    total_milk_collected_days = fields.Integer(string='Total Milk Collected Days', compute='_compute_total_milk_collected_days')
    total_holidays = fields.Integer(string='Total Holidays', compute='_compute_total_holidays')
    bonus_per_liter = fields.Float(string='Bonus per Liter', compute='_compute_bonus_per_liter')
    total_bonus = fields.Float(string='Total Bonus', compute='_compute_total_bonus')
    previous_month_milk_collected = fields.Float(string='Previous Month Milk Collected', compute='_compute_previous_month_milk_collected')

    # farmer related fields
    farmer_code = fields.Char(string='Farmer Code', related='farmer_id.producer_code', readonly=True)
    farmer_address = fields.Text(
        string="Address")

    @api.onchange('farmer_id')
    def _onchange_farmer_id(self):
        if self.farmer_id:
            self.farmer_address = self.farmer_id.contact_address
    farmer_mobile = fields.Char(string='Farmer Mobile', related='farmer_id.mobile', readonly=True)
    farmer_chilling_center_id = fields.Many2one('res.company', string='Farmer Chilling Center', related='farmer_id.company_id', readonly=True)


    @api.depends('farmer_id', 'start_date', 'end_date')
    def _compute_total_milk_collected(self):
        for record in self:
            if record.farmer_id and record.start_date and record.end_date:
                total = self.env['milk.collection.line'].search([
                    ('partner_id', '=', record.farmer_id.id),
                    ('collection_date', '>=', record.start_date),
                    ('collection_date', '<=', record.end_date),
                    ('state', '=', 'complete')
                ])
                record.total_milk_collected = sum(line.quantity for line in total)
            else:
                record.total_milk_collected = 0.0

    @api.depends('farmer_id', 'start_date', 'end_date')
    def _compute_total_milk_collected_days(self):
        for record in self:
            if record.farmer_id and record.start_date and record.end_date:
                collections = self.env['milk.collection.line'].search([
                    ('partner_id', '=', record.farmer_id.id),
                    ('collection_date', '>=', record.start_date),
                    ('collection_date', '<=', record.end_date),
                    ('state', '=', 'complete')
                ])
                # Count unique collection dates
                unique_dates = set(collections.mapped('collection_date'))
                record.total_milk_collected_days = len(unique_dates)
            else:
                record.total_milk_collected_days = 0

    @api.depends('farmer_id', 'start_date', 'end_date', 'chilling_center_id')
    def _compute_total_holidays(self):
        for record in self:
            if record.start_date and record.end_date and record.chilling_center_id:
                start_datetime = fields.Datetime.from_string(f"{record.start_date} 00:00:00")
                end_datetime = fields.Datetime.from_string(f"{record.end_date} 23:59:59")

                holidays = self.env['farmer.holiday'].search([
                    '|', ('company_id', '=', record.chilling_center_id.id),
                    ('company_id', '=', False),
                    ('date_from', '<=', end_datetime),
                    ('date_to', '>=', start_datetime),
                    ('active', '=', True)
                ])
                total_days = 0
                for holiday in holidays:
                    holiday_start = max(holiday.date_from, start_datetime)
                    holiday_end = min(holiday.date_to, end_datetime)
                    total_days += (holiday_end - holiday_start).days + 1
                record.total_holidays = total_days
            else:
                record.total_holidays = 0

    @api.depends('bonus_amount', 'total_milk_collected')
    def _compute_bonus_per_liter(self):
        for record in self:
            if record.total_milk_collected > 0:
                record.bonus_per_liter = record.bonus_amount / record.total_milk_collected
            else:
                record.bonus_per_liter = 0.0

    @api.depends('bonus_per_liter', 'total_milk_collected')
    def _compute_total_bonus(self):
        for record in self:
            record.total_bonus = record.bonus_per_liter * record.total_milk_collected

    @api.depends('farmer_id', 'start_date')
    def _compute_previous_month_milk_collected(self):
        for record in self:
            if record.farmer_id and record.start_date:
                start_date = fields.Date.from_string(record.start_date)
                first_day_previous_month = (start_date.replace(day=1) - timedelta(days=1)).replace(day=1)
                last_day_previous_month = start_date.replace(day=1) - timedelta(days=1)

                previous_month_collections = self.env['milk.collection.line'].search([
                    ('partner_id', '=', record.farmer_id.id),
                    ('collection_date', '>=', first_day_previous_month),
                    ('collection_date', '<=', last_day_previous_month),
                    ('state', '=', 'complete')
                ])
                record.previous_month_milk_collected = sum(line.quantity for line in previous_month_collections)
            else:
                record.previous_month_milk_collected = 0.0


    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('sequence', 'New') == 'New':
                # Get the bonus month from start_date or current date
                bonus_date = vals.get('start_date')
                if bonus_date:
                    if isinstance(bonus_date, str):
                        bonus_date = datetime.strptime(bonus_date, '%Y-%m-%d').date()
                    month_year = bonus_date.strftime('%m%Y')
                else:
                    month_year = datetime.now().strftime('%m%Y')

                # Generate sequence with month/year
                sequence = self.env['ir.sequence'].next_by_code('farmer.bonus') or '00001'
                vals['sequence'] = f"FB/{month_year}/{sequence}"

            if vals.get('name', 'New') == 'New':
                vals['name'] = vals['sequence']

        return super(FarmerBonus, self).create(vals_list)

    def action_confirm(self):
        """Confirm the farmer bonus"""
        for record in self:
            record.write({'state': 'confirmed'})
            record.message_post(body="Farmer bonus confirmed.")

    def action_done(self):
        """Mark the farmer bonus as done"""
        for record in self:
            record.write({'state': 'done'})
            record.message_post(body="Farmer bonus marked as done.")

    def action_draft(self):
        """Reset the farmer bonus to draft"""
        for record in self:
            record.write({'state': 'draft'})
            record.message_post(body="Farmer bonus reset to draft.")

    @api.depends('farmer_id', 'start_date', 'end_date')
    def _compute_milk_collection_count(self):
        """Compute the count of milk collection lines for the farmer in the date range"""
        for record in self:
            if record.farmer_id and record.start_date and record.end_date:
                count = self.env['milk.collection.line'].search_count([
                    ('partner_id', '=', record.farmer_id.id),
                    ('collection_date', '>=', record.start_date),
                    ('collection_date', '<=', record.end_date)
                ])
                record.milk_collection_count = count
                record.total_milk_collected_days = count
            else:
                record.milk_collection_count = 0
                record.total_milk_collected_days = 0

    @api.depends('farmer_id', 'start_date', 'end_date', 'chilling_center_id')
    def _compute_holiday_count(self):
        """Compute the count of holidays for the farmer in the date range and company"""
        for record in self:
            if record.farmer_id and record.start_date and record.end_date and record.chilling_center_id:
                # Convert dates to datetime for comparison with farmer holiday datetime fields
                start_datetime = fields.Datetime.from_string(f"{record.start_date} 00:00:00")
                end_datetime = fields.Datetime.from_string(f"{record.end_date} 23:59:59")

                count = self.env['farmer.holiday'].search_count([
                    ('|'), ('company_id', '=', record.chilling_center_id.id),
                    ('company_id', '=', False),
                    ('date_from', '<=', end_datetime),
                    ('date_to', '>=', start_datetime),
                    ('active', '=', True)
                ])
                record.holiday_count = count
            else:
                record.holiday_count = 0

    @api.depends('farmer_id', 'start_date', 'end_date')
    def _compute_unpaid_dues_amount(self):
        """Compute the sum of unpaid due amounts for the farmer in the date range"""
        for record in self:
            if record.farmer_id and record.start_date and record.end_date:
                dues = self.env['farmer.due'].search([
                    ('farmer_id', '=', record.farmer_id.id),
                    ('due_date', '>=', record.start_date),
                    ('due_date', '<=', record.end_date),
                    ('state', 'not in', ['paid', 'cancelled']),
                    ('active', '=', True)
                ])
                record.unpaid_dues_amount = sum(due.due_amount for due in dues)
            else:
                record.unpaid_dues_amount = 0.0

    def action_view_milk_collections(self):
        """Action to view milk collection lines for this farmer in the bonus date range"""
        self.ensure_one()

        domain = [
            ('partner_id', '=', self.farmer_id.id),
            ('collection_date', '>=', self.start_date),
            ('collection_date', '<=', self.end_date),
            ('state', '=', 'complete')
        ]

        return {
            'name': f'Milk Collections - {self.farmer_id.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'milk.collection.line',
            'view_mode': 'list',
            'domain': domain,
            'context': {
                'default_partner_id': self.farmer_id.id,
                'search_default_group_by_date': 1,
                'create': False,
            },
            'target': 'current',
        }

    def action_view_holidays(self):
        """Action to view farmer holidays in the bonus date range and matching company"""
        self.ensure_one()

        # Convert dates to datetime for comparison with farmer holiday datetime fields
        start_datetime = fields.Datetime.from_string(f"{self.start_date} 00:00:00")
        end_datetime = fields.Datetime.from_string(f"{self.end_date} 23:59:59")

        domain = [
            ('|'), ('company_id', '=', self.chilling_center_id.id), ('company_id', '=', False),
            ('date_from', '<=', end_datetime),
            ('date_to', '>=', start_datetime),
            ('active', '=', True)
        ]

        return {
            'name': f'Holidays - {self.farmer_id.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.holiday',
            'view_mode': 'list,form',
            'domain': domain,
            'context': {
                'default_farmer_id': self.farmer_id.id,
                'default_company_id': self.chilling_center_id.id,
                'create': False,
            },
            'target': 'current',
        }

    def action_view_unpaid_dues(self):
        """Action to view unpaid dues for this farmer in the bonus date range"""
        self.ensure_one()

        domain = [
            ('farmer_id', '=', self.farmer_id.id),
            ('due_date', '>=', self.start_date),
            ('due_date', '<=', self.end_date),
            ('state', 'not in', ['paid', 'cancelled']),
            ('active', '=', True)
        ]

        return {
            'name': f'Unpaid Dues - {self.farmer_id.name}',
            'type': 'ir.actions.act_window',
            'res_model': 'farmer.due',
            'view_mode': 'list,form',
            'domain': domain,
            'context': {
                'default_farmer_id': self.farmer_id.id,
                'default_chilling_center_id': self.chilling_center_id.id,
                'create': False,
            },
            'target': 'current',
        }
