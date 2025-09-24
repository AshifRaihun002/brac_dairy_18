# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError

# Add this new class at the top of the file
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class IncidentResolveWizardLine(models.TransientModel):
    _name = 'fleet.incident.resolve.wizard.line'
    _description = 'Incident Resolution Wizard Milk Transfer Line'

    wizard_id = fields.Many2one('fleet.incident.resolve.wizard', string="Wizard")

    # Use selection fields that match the hardcoded chamber fields on the vehicle
    from_chamber = fields.Selection(
        [
            ('fc', 'Front Chamber'),
            ('mc', 'Middle Chamber'),
            ('rc', 'Rear Chamber'),
        ],
        string="From Chamber",
        required=True
    )
    quantity_to_transfer = fields.Float(string="Quantity to Transfer", required=True)
    to_chamber = fields.Selection(
        [
            ('fc', 'Front Chamber'),
            ('mc', 'Middle Chamber'),
            ('rc', 'Rear Chamber'),
        ],
        string="To Chamber",
        required=True
    )

    @api.constrains('quantity_to_transfer')
    def _check_quantity(self):
        """ Validates the transfer quantity against source and destination capacities. """
        for line in self:
            if line.quantity_to_transfer <= 0:
                raise ValidationError(_("Quantity to transfer must be a positive number."))

            # Map selection values to the actual field names on the vehicle model
            source_field_map = {
                'fc': 'original_vehicle_fc_occupied',
                'mc': 'original_vehicle_mc_occupied',
                'rc': 'original_vehicle_rc_occupied'
            }
            dest_field_map = {
                'fc': 'backup_vehicle_fc_remaining',
                'mc': 'backup_vehicle_mc_remaining',
                'rc': 'backup_vehicle_rc_remaining'
            }

            source_occupied = getattr(line.wizard_id, source_field_map.get(line.from_chamber))
            if line.quantity_to_transfer > source_occupied:
                raise ValidationError(_(
                    "Cannot transfer %.2fL from the %s. It only contains %.2fL."
                ) % (line.quantity_to_transfer, line.from_chamber.upper(), source_occupied))

            dest_remaining = getattr(line.wizard_id, dest_field_map.get(line.to_chamber))
            if line.quantity_to_transfer > dest_remaining:
                raise ValidationError(_(
                    "Cannot transfer %.2fL to the %s. It only has %.2fL of remaining capacity."
                ) % (line.quantity_to_transfer, line.to_chamber.upper(), dest_remaining))




class IncidentResolveWizard(models.TransientModel):
    _name = 'fleet.incident.resolve.wizard'
    _description = 'Fleet Incident Resolution Wizard'

    # --- Fields to gather information ---
    incident_id = fields.Many2one('fleet.trip.incident', string="Incident", readonly=True, required=True)
    original_trip_id = fields.Many2one('fleet.trip', string="Original Trip", readonly=True)

    # Option 1: Releasing Requisitions
    requisition_to_release_ids = fields.Many2many(
        'milk.tanker.requisition',
        string="Requisitions to Release",
        help="Select the requisitions to detach from the original trip and move to a new one."
    )

    # Option 2: Handling the aftermath
    resolution_option = fields.Selection(
        [
            ('create_new', 'Create a new backup trip'),
            ('extend_existing', 'Add requisitions to an existing trip'),
            ('cancel_only', 'Free requisitions and abort trip')
        ],
        string="Action",
        default='create_new',
        required=True
    )

    # Fields for 'create_new' option
    backup_vehicle_id = fields.Many2one(
        'fleet.vehicle',
        string="Backup Vehicle",
        domain="[('state', '=', 'available')]"
    )
    backup_driver_id = fields.Many2one('hr.employee', string='Backup Driver',
                                       domain=[('driver_designation', '=', 'driver'),
                                               ('driver_status', '=', 'available')])

    backup_helper_id = fields.Many2one('hr.employee', string='Backup Helper',
                                       domain=[('driver_designation', '=', 'helper'),
                                               ('driver_status', '=', 'available')])
    # Fields for 'extend_existing' option
    target_trip_id = fields.Many2one(
        'fleet.trip',
        string="Existing Trip to Extend",
        domain="[('state', 'in', ['draft', 'confirmed'])]"
    )

    resolution_notes = fields.Text(string="Resolution Notes", required=True)
    is_milk_transfer_required = fields.Boolean(
        string="Transfer Milk to Backup Vehicle?",
        help="Check this if you need to record the transfer of milk from the original tanker to the backup one."
    )
    milk_transfer_line_ids = fields.One2many(
        'fleet.incident.resolve.wizard.line', 'wizard_id', string="Milk Transfer Lines"
    )

    # --- NEW: Fields to display vehicle capacities for reference ---
    # Original Vehicle
    original_vehicle_fc_occupied = fields.Float(related='original_trip_id.vehicle_id.fc_occupied',
                                                string="Front Chamber Occupied")
    original_vehicle_mc_occupied = fields.Float(related='original_trip_id.vehicle_id.mc_occupied',
                                                string="Middle Chamber Occupied")
    original_vehicle_rc_occupied = fields.Float(related='original_trip_id.vehicle_id.rc_occupied',
                                                string="Rear Chamber Occupied")

    # Backup Vehicle
    backup_vehicle_fc_remaining = fields.Float(related='backup_vehicle_id.fc_remaining',
                                               string="Front Chamber Remaining")
    backup_vehicle_mc_remaining = fields.Float(related='backup_vehicle_id.mc_remaining',
                                               string="Middle Chamber Remaining")
    backup_vehicle_rc_remaining = fields.Float(related='backup_vehicle_id.rc_remaining',
                                               string="Rear Chamber Remaining")

    def _perform_milk_transfer(self):
        """
        NEW: This function handles the logic of updating vehicle chamber capacities.
        """
        self.ensure_one()
        original_vehicle = self.original_trip_id.vehicle_id
        if self.resolution_option == 'extend_existing':
            backup_vehicle = self.target_trip_id.vehicle_id
        else:
            backup_vehicle = self.backup_vehicle_id

        if not backup_vehicle:
            raise UserError(_("A backup vehicle must be selected to perform a milk transfer."))

        # A dictionary to map the selection key to the vehicle model's field name
        field_map = {'fc': 'fc_occupied', 'mc': 'mc_occupied', 'rc': 'rc_occupied'}

        transfer_summary = "<b>Milk Transfer Details:</b><ul>"

        # We accumulate changes to write them once per vehicle
        original_updates = {}
        backup_updates = {}

        for line in self.milk_transfer_line_ids:
            source_field = field_map[line.from_chamber]
            dest_field = field_map[line.to_chamber]
            qty = line.quantity_to_transfer

            # Decrement from original vehicle's chamber
            original_updates[source_field] = original_updates.get(source_field, 0) - qty
            # Increment on backup vehicle's chamber
            backup_updates[dest_field] = backup_updates.get(dest_field, 0) + qty

            transfer_summary += _("<li>Transferred %.2fL from %s (%s) to %s (%s).</li>") % (
                qty, line.from_chamber.upper(), original_vehicle.license_plate,
                line.to_chamber.upper(), backup_vehicle.license_plate
            )

        transfer_summary += "</ul>"

        # Apply updates to the original vehicle
        if original_updates:
            for field, change in original_updates.items():
                original_vehicle[field] -= change

        # Apply updates to the backup vehicle
        if backup_updates:
            for field, change in backup_updates.items():
                backup_vehicle[field] += change

        # Log the detailed summary in the incident's chatter
        self.incident_id.message_post(body=transfer_summary)

    @api.onchange('backup_vehicle_id')
    def _onchange_backup_vehicle(self):
        """ Automatically suggest driver from the selected backup vehicle """
        if self.backup_vehicle_id and self.backup_vehicle_id.bdfp_driver_id:
            self.backup_driver_id = self.backup_vehicle_id.bdfp_driver_id.id
        else:
            self.backup_driver_id = False

        if self.backup_vehicle_id and self.backup_vehicle_id.helper_id:
            self.backup_helper_id = self.backup_vehicle_id.helper_id

    def action_confirm_resolution(self):
        """
        The main logic to process the incident resolution based on user's choices.
        """
        self.ensure_one()
        original_trip = self.original_trip_id
        incident = self.incident_id
        if self.is_milk_transfer_required:
            self._perform_milk_transfer()

        if not self.requisition_to_release_ids and self.resolution_option != 'cancel_only':
            raise UserError(_("You must select at least one requisition to proceed."))
        transfer_picking_states = self.requisition_to_release_ids.mapped('state')
        if 'transferred' in transfer_picking_states and self.resolution_option != 'cancel_only' and not self.is_milk_transfer_required:
            raise UserError(_("All milk transfer pickings must not be in 'Done' state before releasing the incident."))

        # --- Step 1: Release selected requisitions from the original trip ---
        # Find the trip.requisition.line records to unlink
        lines_to_remove = original_trip.trip_requisition_ids.filtered(
            lambda line: line.requisition_id in self.requisition_to_release_ids
        )
        if lines_to_remove:
            # This unlinks the lines from the trip, effectively freeing the requisitions
            lines_to_remove.unlink()

        backup_trip = None
        # --- Step 2: Perform the selected action ---
        if self.resolution_option == 'create_new':
            if not self.backup_vehicle_id:
                raise UserError(_("Please select a Backup Vehicle to create a new trip."))

            # Create new trip requisition lines for the new trip
            new_trip_lines = [(0, 0, {'requisition_id': req.id}) for req in self.requisition_to_release_ids]

            # Create the new backup trip
            backup_trip = self.env['fleet.trip'].create({
                'trip_requisition_ids': new_trip_lines,
                'milk_transfer_ids' : self.milk_transfer_line_ids,
                'vehicle_id': self.backup_vehicle_id.id,
                'driver_id': self.backup_driver_id.id,
                'start_location_id': original_trip.start_location_id.id,
                'ending_location_id': original_trip.ending_location_id.id,
                'state': 'draft',
                'created_from_incident_id': incident.id,
            })

        elif self.resolution_option == 'extend_existing':
            if not self.target_trip_id:
                raise UserError(_("Please select an existing trip to extend."))

            # Add the released requisitions to the target trip
            new_lines_vals = [
                {'requisition_id': req.id, 'trip_id': self.target_trip_id.id}
                for req in self.requisition_to_release_ids
            ]
            self.env['trip.requisition.line'].create(new_lines_vals)

        # --- Step 3: Finalize and log everything ---
        # Abort the original trip
        original_trip.action_abort_trip()

        original_trip.message_post(
            body=_("This trip was aborted due to incident: <b>%s</b>. Requisitions have been moved.") % incident.name)

        # Update the incident record
        incident.write({
            'state': 'resolved',
            'resolution_date': fields.Datetime.now(),
            'description': self.resolution_notes,
            'backup_vehicle_id': self.backup_vehicle_id.id,
            'backup_trip_id': backup_trip.id if backup_trip else False,
        })

        # Post a message to the new/extended trip
        target_message_trip = backup_trip or self.target_trip_id
        if target_message_trip:
            target_message_trip.message_post(
                body=_("Requisitions were added to this trip from Trip <b>%s</b> due to incident <b>%s</b>.") % (
                    original_trip.name, incident.name))

        # Return an action to view the new trip if created
        if backup_trip:
            return {
                'name': _('Backup Trip'),
                'type': 'ir.actions.act_window',
                'res_model': 'fleet.trip',
                'view_mode': 'form',
                'res_id': backup_trip.id,
                'target': 'current',
            }
        return {'type': 'ir.actions.act_window_close'}