# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.api import ondelete
from odoo.exceptions import UserError, ValidationError
from datetime import datetime, timedelta


class FleetCIP(models.Model):
    """
    CIP (Cleaning-in-Progress) Model
    Manages the cleaning and sterilization process for milk tankers
    """
    _name = 'fleet.cip'
    _description = 'Fleet CIP - Cleaning in Progress'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'cip_datetime desc'
    _rec_name = 'name'

    # ==================== General Information ====================
    name = fields.Char(
        string='CIP Reference',
        default='New',
        copy=False,
        readonly=True,
        tracking=True
    )

    # Trip information
    fleet_trip_id = fields.Many2one(
        'fleet.trip',
        string='Trip Id',
        store=True,
        ondelete='cascade',
        help="Fleet Trip of the vehicle"
    )
    trip_id = fields.Many2one(
        'fleet.trip',
        string='Last Trip',
        compute='_compute_trip_info',
        store=True,

        help="Last trip of the vehicle"
    )
    # vehicle_id = fields.Many2one(
    #     'fleet.vehicle',
    #     string='Vehicle No.',
    #     required=True,
    #     tracking=True,
    #     help="Vehicle that requires CIP"
    # )
    # , ('state', '=', 'awaiting_cip')

    vehicle_id = fields.Many2one(
        'fleet.vehicle',
        string='Vehicle No.',
        compute='_compute_vehicle_id',
        inverse='_inverse_vehicle_id',
        store=True,
        tracking=True,
        help="Vehicle that requires CIP"
    )
    
    @api.depends('fleet_trip_id.vehicle_id')
    def _compute_vehicle_id(self):
        for record in self:
            if record.fleet_trip_id and record.fleet_trip_id.vehicle_id:
                record.vehicle_id = record.fleet_trip_id.vehicle_id
    
    def _inverse_vehicle_id(self):
        # This method is called when vehicle_id is set directly
        # We don't need to do anything special here as the vehicle should come from the trip
        pass
    cip_operator_id = fields.Many2one(
        'hr.employee',
        string='CIP Operator',
        default=lambda self: self.env.user.employee_id,
        required=True,
        tracking=True,
        help="The employee who performed the cleaning"
    )

    # ==================== CIP Information ====================
    


    received_from_ids = fields.Many2many(
        'res.company',
        string='Received From',
        compute='_compute_trip_info',
        store=True,
        help="List of Collection Centers from where milk was received"
    )

    dc_no = fields.Char(
        string='DC No.',
        tracking=True,
        help="Delivery Challan number"
    )

    dispatch_date = fields.Date(
        string='Dispatch Date',
        required=True,
        default=fields.Date.context_today,
        tracking=True,
        help="Last Dispatch Date from CC"
    )

    cip_datetime = fields.Datetime(
        string='CIP Date & Time',
        default=fields.Datetime.now,
        required=True,
        tracking=True,
        help="CIP Date & Time"
    )

    # CIP Operator (as selection for done by)
    cip_done_by = fields.Many2one(
        'hr.employee',
        string='CIP Done By',
        required=True,
        tracking=True,
        help="CIP done by which operator"
    )

    cip_done_with = fields.Selection(
        [
            ('nitric_acid', 'Nitric Acid'),
            ('caustic_soda', 'Caustic Soda'),
            ('both', 'Both'),
        ],
        string='CIP Done With',
        required=True,
        tracking=True,
        help="Chemical used for cleaning (e.g., 'Nitric Acid', 'Caustic Soda')"
    )
    tanker_outlet_loc_no = fields.Char(
        string='Tanker Outlet Location No',
        required=True,
        tracking=True,
        help="Outlet location number of the tanker"
    )

    chemical_residue = fields.Selection(
        [
            ('negative', 'Negative'),
            ('positive', 'Positive'),
        ],
        string='Chemical Residue',
        required=True,
        tracking=True,
        help="Chemical residue test result"
    )

    ph_flash_water = fields.Float(
        string='pH of Flash Water',
        required=True,
        digits=(3, 2),
        tracking=True,
        help="pH level of the final rinse water"
    )

    physical_check = fields.Selection(
        [
            ('ok', 'OK'),
            ('not_ok', 'NOT OK'),
        ],
        string='Physical Check',
        required=True,
        tracking=True,
        help="Physical inspection result"
    )

    analyst_id = fields.Many2one(
        'hr.employee',
        string='Analyst',
        required=True,
        tracking=True,
        help="CIP Analyst who verified the cleaning"
    )

    is_cip_checked = fields.Boolean(
        string='Is CIP Checked',
        default=False,
        required=True,
        tracking=True,
        help="Is CIP checked or not"
    )

    # ==================== State Management ====================
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('in_progress', 'In Progress'),
            ('completed', 'Completed'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        default='draft',
        required=True,
        tracking=True
    )

    # ==================== Additional Information ====================
    notes = fields.Text(
        string='Notes',
        help="Any additional comments or observations"
    )

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True
    )

    # ==================== Computed Fields ====================
    @api.depends('vehicle_id')
    def _compute_trip_info(self):
        """Compute trip and received from information based on the selected vehicle"""
        for rec in self:
            if rec.vehicle_id:
                # Get the last completed trip for this vehicle
                last_trip = self.env['fleet.trip'].search([
                    # ('vehicle_id', '=', rec.vehicle_id.id),
                    ('state', 'in', ['awaiting_unloading', 'finished', 'milk_receipted', 'awaiting_cip'])
                ], order='trip_end_time desc', limit=1)
                
                if last_trip:
                    rec.trip_id = last_trip
                    rec.received_from_ids = last_trip.chilling_center_ids
                else:
                    rec.trip_id = False
                    rec.received_from_ids = [(5, 0, 0)]
            else:
                rec.trip_id = False
                rec.received_from_ids = [(5, 0, 0)]

    # ==================== Action Methods ====================
    def action_view_trip(self):
        """
        Action to view the related trip
        :return: Action dictionary to open the trip form view
        """
        self.ensure_one()
        if not self.trip_id:
            return {'type': 'ir.actions.act_window_close'}
            
        return {
            'name': _('Trip'),
            'view_mode': 'form',
            'res_model': 'fleet.trip',
            'res_id': self.trip_id.id,
            'type': 'ir.actions.act_window',
            'target': 'new',
            'flags': {'mode': 'readonly'}
        }

    # ==================== CRUD Methods ====================
    @api.model_create_multi
    def create(self, vals_list):
        """Generate sequence for CIP reference"""
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('fleet.cip') or 'New'
        return super(FleetCIP, self).create(vals_list)

    # ==================== Constraints ====================
    @api.constrains('ph_flash_water')
    def _check_ph_value(self):
        """Validate pH value range"""
        for rec in self:
            if rec.ph_flash_water < 0 or rec.ph_flash_water > 14:
                raise ValidationError(_("pH value must be between 0 and 14."))

    @api.constrains('chemical_residue', 'physical_check')
    def _check_quality_parameters(self):
        """Validate quality parameters"""
        for rec in self:
            if rec.state == 'completed':
                if rec.chemical_residue == 'positive':
                    raise ValidationError(_("Cannot complete CIP with positive chemical residue!"))
                if rec.physical_check == 'not_ok':
                    raise ValidationError(_("Cannot complete CIP when physical check is not OK!"))

    # ==================== Action Methods ====================
    def action_start_cip(self):
        """Start the CIP process"""
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_("Only draft CIP records can be started."))
            
            # Validate vehicle state
            if rec.fleet_trip_id.state != 'awaiting_cip':
                raise UserError(_("Vehicle Trip must be in 'Awaiting CIP' state to start cleaning."))
            
            rec.write({
                'state': 'in_progress',
                'cip_datetime': fields.Datetime.now()
            })

    def action_confirm_completion(self):
        """Confirm CIP completion and update vehicle status"""
        for rec in self:
            # Update the vehicle's CIP information
            if rec.vehicle_id and rec.state != 'completed':
                rec.vehicle_id._update_cip_info(rec)
            if rec.state != 'in_progress':
                raise UserError(_("Only in-progress CIP records can be completed."))
            
            # Validate all required fields are filled
            if not rec.is_cip_checked:
                raise UserError(_("Please check 'Is CIP Checked' before completion."))
            
            # Validate quality parameters
            if rec.chemical_residue == 'positive':
                raise UserError(_("Cannot complete CIP with positive chemical residue. Please re-clean the tanker."))
            
            if rec.physical_check == 'not_ok':
                raise UserError(_("Cannot complete CIP when physical check is not OK. Please re-clean the tanker."))
            
            # Update CIP record
            rec.write({
                'state': 'completed'
            })

            rec.fleet_trip_id._compute_cip_status()

            # Update vehicle status to 'Ready for Trip'
            rec.vehicle_id.write({
                'state': 'available',
                'last_cip_time': rec.cip_datetime,
                'outlet_lock_number': rec.tanker_outlet_loc_no if rec.tanker_outlet_loc_no else rec.vehicle_id.outlet_lock_number,
                'last_cip_time': rec.cip_datetime,
                'outlet_lock_number': rec.tanker_outlet_loc_no if rec.tanker_outlet_loc_no else rec.vehicle_id.outlet_lock_number,
                # Don't set last_cip_id as it expects a different model
            })
            
            # Only update the trip's last CIP time, not the ID
            if rec.trip_id:
                rec.trip_id.write({
                    'last_cip_time': rec.cip_datetime,
                    # Don't set last_cip_id as it expects a fleet.vehicle.cip record
                })
                
                # Update trip state if needed
                if rec.trip_id.state == 'awaiting_cip':
                    rec.trip_id.write({'state': 'finished'})
            
            # Post message on trip
            # rec.vehicle_id.message_post(
            rec.trip_id.message_post(
                body=_("CIP completed on %s by %s. Vehicle is now ready for trip.") % (
                    rec.cip_datetime.strftime('%Y-%m-%d %H:%M:%S'),
                    rec.cip_operator_id.name
                ),
                subject=_("CIP Completed")
            )

    def action_cancel(self):
        """Cancel the CIP process"""
        for rec in self:
            if rec.state == 'completed':
                raise UserError(_("Cannot cancel completed CIP records."))
            
            rec.write({
                'state': 'cancelled'
            })

    def action_reset_to_draft(self):
        """Reset to draft"""
        for rec in self:
            rec.write({
                'state': 'draft'
            })

    # ==================== Scheduled Actions ====================
    @api.model
    def _cron_check_cip_time(self):
        """
        Scheduled action to check time since last CIP
        Rules:
        - If < 24 hours: Vehicle is clean and available for dispatch
        - If 24-48 hours: Sterilization required
        - If > 48 hours: Full CIP required again
        """

        ## self.ensure_one()
        # trips=self.search([]).fleet_trip_id
        # vehicles=trips.vehicle_id
        # all_latest_trips=vehicles.mapped('trip_ids').sorted(key=lambda x: x.trip_start_time, reverse=True)
        # latest_trips = all_latest_trips[:1]
        # need_cip_ids = list(set(trips.ids) - set(latest_trips.ids))

        vehicles = self.env['fleet.vehicle'].search([
            ('fleet_body_type', '=', 'tanker'),
            ('state', '=', 'available'),
            ('last_cip_time', '!=', False)
        ])
        
        now = fields.Datetime.now()

        # for rec in self:
        #     if rec.trip_id:
        #        if not rec.vehicle_id.last_cip_time:
        #            self.trip_id.write({
        #                'cip_status': 'unknown',
        #            })
        
        for vehicle in vehicles:
            if not vehicle.last_cip_time:
                continue
            
            time_since_cip = (now - vehicle.last_cip_time).total_seconds() / 3600  # Hours
            
            if time_since_cip > 48:
                # Requires full CIP
                vehicle.write({
                    'state': 'awaiting_cip',
                    'cip_status': 'requires_full_cip'
                })
                if self.trip_id:
                    self.trip_id.write({
                        'state': 'awaiting_cip',
                    })
                    self.write({
                        'state': 'draft',
                    })

                vehicle.message_post(
                    body=_("Vehicle requires full CIP process (>48 hours since last CIP)."),
                    subject=_("CIP Required")
                )
            elif time_since_cip > 24 and time_since_cip <= 48:
                # Requires sterilization only
                vehicle.write({
                    'cip_status': 'requires_sterilization'
                })
                vehicle.message_post(
                    body=_("Vehicle requires sterilization (24-48 hours since last CIP)."),
                    subject=_("Sterilization Required")
                )
            else:
                # Clean and available
                vehicle.write({
                    'cip_status': 'clean'
                })
                if self.trip_id:
                    self.trip_id.write({
                        'state': 'finished',
                    })
                    self.write({
                        'state': 'completed'
                    })

    @api.depends('name', 'vehicle_id', 'vehicle_id.name')
    def _compute_display_name(self):
        """Compute display name to show CIP reference with vehicle"""
        for rec in self:
            name = rec.name
            if rec.vehicle_id:
                name = f"{rec.name} - {rec.vehicle_id.name}"
            rec.display_name = name
