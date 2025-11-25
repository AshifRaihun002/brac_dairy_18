from odoo import fields, models, api, _
from odoo.exceptions import UserError, ValidationError
from datetime import datetime, timedelta


class ChillingCenter(models.Model):
    _inherit = 'res.company'

    tanker_entry_id = fields.Many2one('tanker.entry.in', string='Tanker Entry')


class MilkDeliveryChallan(models.Model):
    _inherit = 'milk.transfer'
    tanker_entry_id = fields.Many2one('tanker.entry.in', string='Tanker Entry')


class InheritFleetTrip(models.Model):
    _inherit = 'fleet.trip'
    gate_in_id = fields.Many2one('tanker.entry.in', string='Gate In')


class TankerEntry(models.Model):
    _name = 'tanker.entry.in'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = 'Tanker Gate Entry'
    _rec_name = 'seq'
    _order = 'id desc'
    _inherit = ['portal.mixin', 'mail.thread', 'mail.activity.mixin']

    # Sequence field
    seq = fields.Char(string='Trip ID', default='New', copy=False)

    # General Information
    gate_entry_datetime = fields.Datetime(
        string='Entry Date-Time',
        default=fields.Datetime.now,
        tracking=True
    )
    # dispatch_datetime = fields.Datetime(
    #     string='Dispatch Date-Time',
    #     required=True,
    #     tracking=True
    # )
    # time_difference = fields.Char(
    #     string='Time Difference (HH:MM)',
    #     compute='_compute_time_difference',
    #     store=True,
    #
    # )
    # time_taken = fields.Char(
    #     string='Time Taken (Gate-out to Gate-in)',
    #     compute='_compute_time_taken',
    #     store=True,
    #
    # )

    trip_id = fields.Many2one(
        'fleet.trip',
        string='Current Trip',
    )

    receiving_dairy = fields.Char(
        string='Receiving Dairy',
        default=lambda self: self.env.user.company_id.name,

    )

    movement_type = fields.Selection(string='Movement Type', related='trip_id.movement_type', store=True)

    # Quality Control
    quality_check_ids = fields.One2many('quality.check.custom', 'tanker_entry_id', string='Quality Checks')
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

    # dc_no = fields.Char(
    #     string='DC No.',
    #     related='trip_id.dc_number',
    #
    #     store=True
    # )
    chilling_centers = fields.One2many(
        'res.company',
        'tanker_entry_id',
        string='Chilling Center(s)',
        compute='_compute_chilling_centers',
    )

    @api.depends('trip_id')
    def _compute_chilling_centers(self):
        for rec in self:
            rec.chilling_centers = rec.trip_id.chilling_center_ids

    milk_transfer_ids = fields.One2many(
        'milk.transfer',
        'tanker_entry_id',
        compute='_compute_transfer_ids'
    )

    @api.depends('trip_id')
    def _compute_transfer_ids(self):
        for rec in self:
            rec.milk_transfer_ids = rec.trip_id.milk_transfer_ids

    fc_lock_no = fields.Char('FC Lock No', related='vehicle_id.fc_current_lock_number', store=True)
    mc_lock_no = fields.Char('MC Lock No', related='vehicle_id.mc_current_lock_number', store=True)
    rc_lock_no = fields.Char('RC Lock No', related='vehicle_id.rc_current_lock_number', store=True)

    fc_remarks = fields.Char('FC Remarks')
    mc_remarks = fields.Char('MC Remarks')
    rc_remarks = fields.Char('RC Remarks')

    outlet_seal_no = fields.Char(
        string='Outlet Seal Number',
        related='vehicle_id.outlet_lock_number',
        store=True
    )

    # Compartment Information
    # compartment_line_ids = fields.One2many(
    #     'tanker.entry.compartment.line',
    #     'tanker_entry_id',
    #     string='Compartments',
    #     required=True
    # )

    # Status fields
    state = fields.Selection([
        ('draft', 'Draft'),
        # ('confirm', 'Confirm'),
        ('awaiting_qc', 'Awaiting QC'),
        ('qc_in_progress', 'QC In Progress'),
        ('qc_completed', 'QC Completed'),
        ('in_progress', 'In Progress'),
        ('done', 'Done'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True)

    # Validation flags
    fc_seal_ok = fields.Boolean(string='FC Seal OK', default=False)
    mc_seal_ok = fields.Boolean(string='MC Seal OK', default=False)
    rc_seal_ok = fields.Boolean(string='RC Seal OK', default=False)
    outlet_seal_ok = fields.Boolean(string='Outlet Seal OK', default=False)
    log_id = fields.Many2one('fleet.vehicle.log', string='Log')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

    def action_confirm(self):
        self.ensure_one()
        # if not self.trip_id.ending_odometer:
        #     raise UserError("Please enter the Ending Odometer reading before Gate Out.")
        log_sudo = self.env['fleet.vehicle.log'].sudo()
        in_log = log_sudo._create_trip_log(trip_id=self.trip_id.id, company_id=self.env.company.id,
                                           event_type='gate_in', time_stamp=self.gate_entry_datetime,
                                           remarks=f'Automated Gate In at {self.env.company.name}')
        self.log_id = in_log.id
        self.trip_id.write(
            {'state': 'awaiting_gross_weight', 'trip_end_time': self.gate_entry_datetime, 'gate_in_id': self.id})
        self.trip_id.driver_id.write({'driver_status': 'available'})
        self.trip_id.helper_id.write({'driver_status': 'available'})
        self.trip_id._assign_subroute_from_stops()
        self.vehicle_id.write({'state': 'awaiting_gross_weight'})
        # self.write({'state': 'confirm'})
        self.write({'state': 'done'})
        if not self.trip_id.milk_transfer_ids:
            raise UserError(_("No challan found for this trip."))
        self.env['weight.management'].sudo().create({
            'trip_id': self.trip_id.id,
            'company_id': self.env.company.id,
        })

    #     # Computed methods
    #     @api.depends('dispatch_datetime', 'entry_datetime')
    #     def _compute_time_difference(self):
    #         for record in self:
    #             if record.dispatch_datetime and record.entry_datetime:
    #                 diff = record.entry_datetime - record.dispatch_datetime
    #                 hours, remainder = divmod(diff.total_seconds(), 3600)
    #                 minutes = remainder // 60
    #                 record.time_difference = f"{int(hours):02d}:{int(minutes):02d}"
    #             else:
    #                 record.time_difference = "00:00"
    #
    #     @api.depends('entry_datetime')
    #     def _compute_time_taken(self):
    #         # This would need integration with gate-out system
    #         # Placeholder implementation
    #         for record in self:
    #             record.time_taken = "00:00"  # To be implemented
    #
    #     @api.depends('compartment_line_ids.seal_check')
    #     def _compute_all_seals_ok(self):
    #         for record in self:
    #             if record.compartment_line_ids:
    #                 record.all_seals_ok = all(
    #                     line.seal_check == 'yes' for line in record.compartment_line_ids
    #                 )
    #             else:
    #                 record.all_seals_ok = False
    #
    #     # Override create method to generate sequence
    @api.model_create_multi
    def create(self, val_lists):
        for vals in val_lists:
            if vals.get('seq', 'New') == 'New':
                vals['seq'] = self.env['ir.sequence'].next_by_code('tanker.entry.in.sequence') or 'New'
        return super(TankerEntry, self).create(val_lists)
#
#     # Onchange methods
#     @api.onchange('vehicle_id')
#     def _onchange_vehicle_id(self):
#         if self.vehicle_id:
#             # Get the current active trip for the vehicle
#             current_trip = self.env['vehicle.trip'].search([
#                 ('vehicle_id', '=', self.vehicle_id.id),
#                 ('state', '=', 'in_progress')
#             ], limit=1)
#
#             if current_trip:
#                 self.trip_id = current_trip.id
#
#                 # Auto-create compartment lines based on trip data
#                 compartment_lines = []
#                 for comp in current_trip.compartment_ids:
#                     compartment_lines.append((0, 0, {
#                         'compartment_name': comp.name,
#                         'expected_seal_no': comp.seal_no,
#                         'route': comp.route,
#                         'chilling_center': comp.chilling_center_id.name,
#                         'delivery_challan': comp.delivery_challan
#                     }))
#                 self.compartment_line_ids = compartment_lines
#
#     # Action methods
#     def action_submit(self):
#         self.ensure_one()
#         # Validate all mandatory fields
#         if not self.vehicle_id:
#             raise UserError("Vehicle selection is mandatory.")
#
#         if not self.compartment_line_ids:
#             raise UserError("Compartment information is required.")
#
#         # Check if any seal verification failed
#         if not self.all_seals_ok:
#             # Send alert to shift manager
#             self._send_seal_alert()
#             raise UserError("Seal verification failed. Alert sent to shift manager.")
#
#         # Update status
#         self.write({'state': 'awaiting_gross_weight'})
#
#         return {
#             'type': 'ir.actions.client',
#             'tag': 'display_notification',
#             'params': {
#                 'title': 'Success',
#                 'message': 'Tanker entry submitted successfully. Status: Awaiting Gross Weight',
#                 'type': 'success',
#                 'sticky': False,
#             }
#         }
#
#     def _send_seal_alert(self):
#         """Send alert to shift manager when seal verification fails"""
#         shift_manager_group = self.env.ref('milk_receipt.group_shift_manager')
#         managers = shift_manager_group.users
#
#         for manager in managers:
#             self.activity_schedule(
#                 'milk_receipt.mail_activity_seal_verification_failed',
#                 user_id=manager.id,
#                 note=f'Tanker {self.vehicle_id.name} failed seal verification. Please review.'
#             )
#
#
# class TankerEntryCompartmentLine(models.Model):
#     _name = 'tanker.entry.compartment.line'
#     _description = 'Tanker Compartment Line'
#
#     tanker_entry_id = fields.Many2one(
#         'tanker.entry.in',
#         string='Tanker Entry',
#         required=True,
#         ondelete='cascade'
#     )
#
#     compartment_name = fields.Char(
#         string='Compartment',
#         required=True,
#
#     )
#
#     seal_check = fields.Selection([
#         ('yes', 'Yes'),
#         ('no', 'No')
#     ], string='Seal Check', required=True, tracking=True)
#
#     physical_seal_no = fields.Char(
#         string='Physical Seal No.',
#         required=True,
#         tracking=True
#     )
#
#     expected_seal_no = fields.Char(
#         string='Expected Seal No.',
#
#     )
#
#     route = fields.Char(
#         string='Route',
#
#     )
#
#     chilling_center = fields.Char(
#         string='Chilling Center',
#
#     )
#
#     delivery_challan = fields.Char(
#         string='Delivery Challan',
#
#     )
#
#     # Validation method
#     @api.constrains('seal_check', 'physical_seal_no')
#     def _check_seal_verification(self):
#         for line in self:
#             if line.seal_check == 'yes' and not line.physical_seal_no:
#                 raise ValidationError("Physical seal number is required when seal check is 'Yes'")
