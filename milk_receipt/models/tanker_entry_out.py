from odoo import fields, models, api
from odoo.exceptions import UserError, ValidationError
from datetime import datetime


class InheritFleetTrip(models.Model):
    _inherit = 'fleet.trip'

    gate_out_id = fields.Many2one('tanker.entry.out', string='Gate Out')

    def _create_draft_gate_out(self):
        for trip in self:
            if trip.state == 'awaiting_gate_out' and not trip.gate_out_id:
                trip.gate_out_id = self.env['tanker.entry.out'].sudo().create({
                    'trip_id': trip.id,
                    'state': 'draft',
                })

    def action_confirm(self):
        for trip in self:
            res = super(InheritFleetTrip, trip).action_confirm()
            trip._create_draft_gate_out()
            return res

    def action_cancel(self):
        for trip in self:
            res = super(InheritFleetTrip, trip).action_cancel()
            trip.gate_out_id.state = 'cancelled'
            return res


class TankerOut(models.Model):
    _name = 'tanker.entry.out'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = 'Tanker Gate Out'
    _rec_name = 'vehicle_id'
    _order = 'id desc'

    seq = fields.Char(string='Sequence', default='New')

    # Main reference to the trip
    trip_id = fields.Many2one(
        'fleet.trip',
        string='Trip Reference',
        domain="[('state', 'in', ('confirmed','awaiting_gate_out'))]",
        required=True,
        tracking=True
    )
    movement_type = fields.Selection(string='Movement Type', related='trip_id.movement_type', store=True)

    # Related fields from trip
    vehicle_id = fields.Many2one(
        'fleet.vehicle',
        string='Vehicle No',
        related='trip_id.vehicle_id',
        readonly=True,
        store=True
    )

    driver_id = fields.Many2one(
        'hr.employee',
        string='Driver',
        related='trip_id.driver_id',
        readonly=True,
        store=True
    )
    helper_id = fields.Many2one(
        'hr.employee',
        string='Helper',
        related='trip_id.helper_id',
        store=True
    )

    driver_name = fields.Char(
        string='Driver Name',
        related='driver_id.name',
        readonly=True,
        store=True
    )

    chilling_center_ids = fields.Many2many(
        'res.company',
        string='Chilling Center(s)',
        related='trip_id.chilling_center_ids',
        readonly=True
    )

    log_id = fields.Many2one('fleet.vehicle.log', string='Log')
    fc_lock_no = fields.Char('FC Lock No', related='vehicle_id.fc_current_lock_number', store=True)
    mc_lock_no = fields.Char('MC Lock No', related='vehicle_id.mc_current_lock_number', store=True)
    rc_lock_no = fields.Char('RC Lock No', related='vehicle_id.rc_current_lock_number', store=True)

    outlet_seal_no = fields.Char(
        string='Outlet Seal Number',
        related='vehicle_id.outlet_lock_number',
        store=True
    )
    # Reference to tanker entry for time tracking
    # tanker_entry_id = fields.Many2one(
    #     'tanker.entry.in',
    #     string='Tanker Entry Reference',
    #     compute='_compute_tanker_entry_id',
    #     store=True,
    #     readonly=True
    # )

    # Time Information
    # entry_datetime = fields.Datetime(
    #     string='Entry Time',
    #     # related='tanker_entry_id.entry_datetime',
    #     readonly=True,
    #     store=True
    # )
    #
    # exit_datetime = fields.Datetime(
    #     string='Exit Time',
    #     readonly=True,
    #     tracking=True
    # )
    #
    # time_on_site = fields.Char(
    #     string='Time on Site (HH:MM)',
    #     compute='_compute_time_on_site',
    #     store=True,
    #     readonly=True
    # )
    # Status

    gate_out_datetime = fields.Datetime(
        string='Gate Out Time',
        default=fields.Datetime.now,
    )
    state = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Done'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', tracking=True)

    # Computed methods
    # @api.depends('trip_id')
    # def _compute_tanker_entry_id(self):
    #     for record in self:
    #         if record.trip_id:
    #             # Find the tanker entry for this trip
    #             tanker_entry = self.env['tanker.entry.in'].search([
    #                 ('trip_id', '=', record.trip_id.id),
    #                 ('state', 'in', ['completed', 'awaiting_gate_out'])
    #             ], limit=1, order='id desc')
    #             record.tanker_entry_id = tanker_entry.id if tanker_entry else False
    #         else:
    #             record.tanker_entry_id = False

    # @api.depends('entry_datetime', 'exit_datetime')
    # def _compute_time_on_site(self):
    #     for record in self:
    #         if record.entry_datetime and record.exit_datetime:
    #             diff = record.exit_datetime - record.entry_datetime
    #             hours, remainder = divmod(diff.total_seconds(), 3600)
    #             minutes = remainder // 60
    #             record.time_on_site = f"{int(hours):02d}:{int(minutes):02d}"
    #         else:
    #             record.time_on_site = "00:00"

    # Override write method to prevent edits on done records
    # def write(self, vals):
    #     for record in self:
    #         if record.state == 'done':
    #             raise UserError("Cannot modify a completed Tanker Out record.")
    #     return super(TankerEntryOut, self).write(vals)

    # Onchange method to auto-populate data when trip is selected
    # @api.onchange('trip_id')
    # def _onchange_trip_id(self):
    #     if self.trip_id:
    #         # Auto-populate related data
    #         # self._compute_tanker_entry_id()
    #         pass
    # Action methods

    @api.model_create_multi
    def create(self, val_lists):
        for vals in val_lists:
            if vals.get('seq', 'New') == 'New':
                vals['seq'] = self.env['ir.sequence'].next_by_code('tanker.entry.out.sequence') or 'New'
        return super(TankerOut, self).create(val_lists)

    def action_confirm_exit(self):
        self.ensure_one()
        self.trip_id._validate_capacity()
        # if not self.trip_id.starting_odometer:
        #     raise UserError("Please enter the Starting Odometer reading before Gate Out.")
        log_sudo = self.env['fleet.vehicle.log'].sudo()
        out_log = log_sudo._create_trip_log(trip_id=self.trip_id.id, company_id=self.env.company.id,
                                            event_type='gate_out', time_stamp=self.gate_out_datetime,
                                            remarks=f'Automated Gate Out at {self.env.company.name}')
        self.log_id = out_log.id
        self.trip_id.write({'state': 'in_progress', 'trip_start_time': self.gate_out_datetime, 'gate_out_id': self.id})
        self.write({'state': 'done'})

        self.vehicle_id.write({'state': 'in_trip'})
        self.driver_id.write({'driver_status': 'in_trip'})
        self.helper_id.write({'driver_status': 'in_trip'})

        # Validate record is in draft state
        # if self.state != 'draft':
        #     raise UserError("Only draft records can be confirmed for exit.")
        #
        # # Validate we have a tanker entry reference
        # if not self.tanker_entry_id:
        #     raise UserError("No tanker entry found for this trip. Please complete the tanker entry process first.")
        #
        # # Set exit time to current time
        # self.write({
        #     'exit_datetime': fields.Datetime.now(),
        #     'state': 'done'
        # })
        #
        # # Update related tanker entry status
        # if self.tanker_entry_id:
        #     self.tanker_entry_id.write({'state': 'completed'})
        #
        # # Update fleet trip status
        # if self.trip_id:
        #     self.trip_id.write({'state': 'finished'})
        #
        # return {
        #     'type': 'ir.actions.client',
        #     'tag': 'display_notification',
        #     'params': {
        #         'title': 'Success',
        #         'message': 'Tanker exit confirmed successfully. Record is now closed.',
        #         'type': 'success',
        #         'sticky': False,
        #     }
        # }
        # pass

    # # Constraint to ensure one gate out per trip
    # @api.constrains('trip_id')
    # def _check_unique_trip(self):
    #     for record in self:
    #         if self.search_count([
    #             ('trip_id', '=', record.trip_id.id),
    #             ('id', '!=', record.id),
    #             ('state', '=', 'done')
    #         ]) > 0:
    #             raise ValidationError("A gate out record already exists for this trip.")
