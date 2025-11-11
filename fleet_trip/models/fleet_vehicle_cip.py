# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class FleetVehicleCIP(models.Model):
    _name = 'fleet.vehicle.cip'
    _description = 'Vehicle Clean in Place (CIP) Record'
    _order = 'create_date desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(
        string='Reference',
        required=True,
        readonly=True,
        default=lambda self: _('New'),
        copy=False,
        tracking=True
    )

    vehicle_id = fields.Many2one(
        'fleet.vehicle',
        string='Vehicle',
        required=True,
        tracking=True
    )

    trip_id = fields.Many2one(
        'fleet.trip',
        string='Trip',
        tracking=True
    )

    cip_datetime = fields.Datetime(
        string='CIP Date/Time',
        default=fields.Datetime.now,
        required=True,
        tracking=True
    )

    cip_operator_id = fields.Many2one(
        'hr.employee',
        string='Operator',
        required=True,
        tracking=True
    )

    state = fields.Selection([
        ('draft', 'Draft'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True)

    notes = fields.Text('Notes')

    # Add any additional fields as needed for your CIP process
    cleaning_agent = fields.Char('Cleaning Agent')
    temperature = fields.Float('Temperature (°C)')
    duration = fields.Float('Duration (minutes)')

    # Relations
    checklist_line_ids = fields.One2many(
        'fleet.vehicle.cip.checklist.line',
        'cip_id',
        string='Checklist Items'
    )

    @api.model_create_multi
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('fleet.vehicle.cip') or _('New')
        return super(FleetVehicleCIP, self).create(vals)

    def action_confirm(self):
        self.ensure_one()
        self.state = 'in_progress'

    def action_complete(self):
        self.ensure_one()
        self.state = 'completed'
        # Update the last CIP info on the vehicle and trip
        if self.vehicle_id:
            self.vehicle_id._compute_last_cip_info()
        if self.trip_id:
            self.trip_id._compute_last_cip_info()

    def action_cancel(self):
        self.ensure_one()
        self.state = 'cancelled'


class FleetVehicleCIPChecklistLine(models.Model):
    _name = 'fleet.vehicle.cip.checklist.line'
    _description = 'CIP Checklist Line'

    cip_id = fields.Many2one('fleet.vehicle.cip', string='CIP Record')
    item = fields.Char('Checklist Item', required=True)
    is_checked = fields.Boolean('Completed', default=False)
    notes = fields.Char('Notes')


# Add the trip_id field to the fleet.trip model if not already present
class FleetTrip(models.Model):
    _inherit = 'fleet.trip'

    cip_ids = fields.One2many('fleet.vehicle.cip', 'trip_id', string='CIP Records')


# Add the cip_ids field to the fleet.vehicle model if not already present
class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'

    cip_ids = fields.One2many('fleet.vehicle.cip', 'vehicle_id', string='CIP Records')
    last_cip_time = fields.Datetime('Last CIP Time', compute='_compute_last_cip_info', store=True)
    last_cip_id = fields.Many2one('fleet.vehicle.cip', 'Last CIP', compute='_compute_last_cip_info', store=True,
                                  ondelete='set null')

    @api.depends('cip_ids', 'cip_ids.state', 'cip_ids.cip_datetime')
    def _compute_last_cip_info(self):
        cip_model = self.env['fleet.vehicle.cip'].sudo()
        for vehicle in self:
            # Only search for completed CIPs
            last_cip = cip_model.search([
                ('vehicle_id', '=', vehicle.id),
                ('state', '=', 'completed')
            ], order='cip_datetime desc', limit=1)

            # Update fields safely
            vehicle.last_cip_id = last_cip.id if last_cip else False
            vehicle.last_cip_time = last_cip.cip_datetime if last_cip else False
