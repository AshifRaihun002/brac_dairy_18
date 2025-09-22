# -*- coding: utf-8 -*-

from odoo import api, fields, models
from datetime import datetime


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



    active = fields.Boolean(string='Active', default=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('done', 'Done')
    ], string='State', default='draft', tracking=True)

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
