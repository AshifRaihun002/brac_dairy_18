# Replace your entire wizard file with this updated version.

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class IncidentResolveWizardLine(models.TransientModel):
    # This sub-model for transfer lines remains the same as before.
    _name = 'fleet.incident.resolve.wizard.line'
    _description = 'Incident Resolution Wizard Milk Transfer Line'
    # ... (no changes needed in this class)
    wizard_id = fields.Many2one('fleet.incident.resolve.wizard', string="Wizard")
    from_chamber = fields.Selection(
        [('fc', 'Front Chamber'), ('mc', 'Middle Chamber'), ('rc', 'Rear Chamber')],
        string="From Chamber", required=True
    )
    quantity_to_transfer = fields.Float(string="Quantity to Transfer", required=True)
    to_chamber = fields.Selection(
        [('fc', 'Front Chamber'), ('mc', 'Middle Chamber'), ('rc', 'Rear Chamber')],
        string="To Chamber", required=True
    )

    @api.constrains('quantity_to_transfer')
    def _check_quantity(self):
        for line in self:
            if line.quantity_to_transfer <= 0:
                raise ValidationError(_("Quantity to transfer must be a positive number."))
            source_field_map = {
                'fc': 'original_vehicle_fc_occupied', 'mc': 'original_vehicle_mc_occupied',
                'rc': 'original_vehicle_rc_occupied'
            }
            dest_field_map = {
                'fc': 'backup_vehicle_fc_remaining', 'mc': 'backup_vehicle_mc_remaining',
                'rc': 'backup_vehicle_rc_remaining'
            }
            source_occupied = getattr(line.wizard_id, source_field_map.get(line.from_chamber))
            # if line.quantity_to_transfer > source_occupied:
            #     raise ValidationError(_("Cannot transfer %.2fL from the %s. It only contains %.2fL.") % (
            #         line.quantity_to_transfer, line.from_chamber.upper(), source_occupied))
            # dest_remaining = getattr(line.wizard_id, dest_field_map.get(line.to_chamber))
            # if line.quantity_to_transfer > dest_remaining:
            #     raise ValidationError(_("Cannot transfer %.2fL to the %s. It only has %.2fL of remaining capacity.") % (
            #         line.quantity_to_transfer, line.to_chamber.upper(), dest_remaining))


class IncidentResolveWizard(models.TransientModel):
    _name = 'fleet.incident.resolve.wizard'
    _description = 'Fleet Incident Resolution Wizard'

    # --- Core fields ---
    incident_id = fields.Many2one('fleet.trip.incident', string="Incident", readonly=True, required=True)
    original_trip_id = fields.Many2one('fleet.trip', string="Original Trip", readonly=True)

    # --- Requisition Management ---
    requisition_to_release_ids = fields.Many2many(
        'milk.tanker.requisition',
        string="All Affected Requisitions",
        help="Select all requisitions that were part of the original trip."
    )

    # NEW: Computed fields to automatically categorize requisitions
    transferred_requisition_ids = fields.Many2many(
        'milk.tanker.requisition',
        string="Collected Requisitions (Milk in Tanker)",
        compute='_compute_requisition_groups',
        readonly=True
    )
    uncollected_requisition_ids = fields.Many2many(
        'milk.tanker.requisition',
        string="Uncollected Requisitions (To be rescheduled)",
        compute='_compute_requisition_groups',
        readonly=True
    )
    has_transferred_reqs = fields.Boolean(compute='_compute_requisition_groups')

    # NEW: Action for collected milk
    milk_action = fields.Selection(
        [
            ('transfer', 'Transfer Collected Milk'),
            ('abandon', 'Abandon Collected Milk'),
        ],
        string="Action for Collected Milk",
        default='transfer'
    )

    # --- Resolution and Backup Trip Options ---
    # resolution_option = fields.Selection(
    #     [
    #         ('create_new', 'Create a new backup trip for uncollected requisitions'),
    #         ('extend_existing', 'Add uncollected requisitions to an existing trip'),
    #         ('cancel_only', 'Free uncollected requisitions (no new trip)')
    #     ],
    #     string="Action for Uncollected Requisitions",
    #     default='create_new', required=True
    # )
    resolution_option = fields.Selection(
        [
            ('cancel_only', 'Free uncollected requisitions (no new trip)')
        ],
        string="Action for Uncollected Requisitions",
        default='cancel_only', required=True
    )
    target_trip_id = fields.Many2one('fleet.trip', string="Existing Trip to Extend",
                                     domain="[('state', 'in', ['draft', 'confirmed'])]")
    backup_vehicle_id = fields.Many2one('fleet.vehicle', string="Backup Vehicle",
                                        domain="[('state', '=', 'available')]",related='target_trip_id.vehicle_id',readonly=False,store=True)
    backup_driver_id = fields.Many2one('hr.employee', string='Backup Driver',
                                       domain=[('driver_designation', '=', 'driver'),
                                               ('driver_status', '=', 'available')],related='target_trip_id.driver_id',readonly=False,store=True)

    resolution_notes = fields.Text(string="Resolution Notes", required=True)

    # --- Milk Transfer Section ---
    milk_transfer_line_ids = fields.One2many('fleet.incident.resolve.wizard.line', 'wizard_id',
                                             string="Milk Transfer Lines")
    # Reference fields for capacities (no change)
    original_vehicle_fc_occupied = fields.Float(related='original_trip_id.vehicle_id.fc_occupied')
    original_vehicle_mc_occupied = fields.Float(related='original_trip_id.vehicle_id.mc_occupied')
    original_vehicle_rc_occupied = fields.Float(related='original_trip_id.vehicle_id.rc_occupied')
    backup_vehicle_fc_remaining = fields.Float(related='backup_vehicle_id.fc_remaining')
    backup_vehicle_mc_remaining = fields.Float(related='backup_vehicle_id.mc_remaining')
    backup_vehicle_rc_remaining = fields.Float(related='backup_vehicle_id.rc_remaining')

    @api.depends('requisition_to_release_ids')
    def _compute_requisition_groups(self):
        """NEW: Automatically splits requisitions into two groups based on their state."""
        for wizard in self:
            transferred = wizard.requisition_to_release_ids.filtered(lambda r: r.state == 'transferred')
            # uncollected = wizard.requisition_to_release_ids - transferred
            uncollected = wizard.requisition_to_release_ids

            wizard.transferred_requisition_ids = [(6, 0, transferred.ids)]
            wizard.uncollected_requisition_ids = [(6, 0, uncollected.ids)]
            wizard.has_transferred_reqs = bool(transferred)

    def _perform_milk_transfer(self,backup_trip):
        # ... (This method remains the same)
        self.ensure_one()
        if not backup_trip:
            raise UserError(_("A backup trip must be selected to perform a milk transfer."))
        original_vehicle = self.original_trip_id.vehicle_id
        backup_vehicle = self.backup_vehicle_id
        if not backup_vehicle:
            raise UserError(_("A backup vehicle must be selected to perform a milk transfer."))
        field_map = {'fc': 'fc_occupied', 'mc': 'mc_occupied', 'rc': 'rc_occupied'}
        challan_fields = {'fc': 'chamber_fc_quantity_ltr', 'mc': 'chamber_mc_quantity_ltr',
                          'rc': 'chamber_rc_quantity_ltr'}
        transfer_summary = "<b>Milk Transfer Details:</b><ul>"
        original_updates = {}
        backup_updates = {}
        source_challan = []
        dest_challan = []
        for line in self.milk_transfer_line_ids:
            source_field = field_map[line.from_chamber]
            dest_field = field_map[line.to_chamber]
            source_challan.append(challan_fields[line.from_chamber])
            dest_challan.append(challan_fields[line.to_chamber])
            qty = line.quantity_to_transfer
            original_updates[source_field] = original_updates.get(source_field, 0) - qty
            backup_updates[dest_field] = backup_updates.get(dest_field, 0) + qty
            transfer_summary += _("<li>Transferred %.2fL from %s (%s) to %s (%s).</li>") % (
                qty, line.from_chamber.upper(), original_vehicle.license_plate,
                line.to_chamber.upper(), backup_vehicle.license_plate)
        transfer_summary += "</ul>"
        if original_updates:
            for field, change in original_updates.items():
                original_vehicle[field] += change
        if backup_updates:
            for field, change in backup_updates.items():
                backup_vehicle[field] += change

        for transfer in self.transferred_requisition_ids.milk_transfer_ids:
            transfer.write({'trip_id':backup_trip.id})

            if len(source_challan)==3:
                transfer[source_challan[0]], transfer[source_challan[1]], transfer[source_challan[2]] = transfer[
                    dest_challan[0]], transfer[dest_challan[1]], transfer[dest_challan[2]]
            else:
                transfer[source_challan[0]], transfer[source_challan[1]] = transfer[
                    dest_challan[0]], transfer[dest_challan[1]]

        new_trip_lines = [(0, 0, {'requisition_id': req.id}) for req in self.transferred_requisition_ids]
        backup_trip.trip_requisition_ids = new_trip_lines

        self.incident_id.message_post(body=transfer_summary)

    @api.onchange('backup_vehicle_id')
    def _onchange_backup_vehicle(self):
        # ... (This method remains the same)
        if self.backup_vehicle_id and self.backup_vehicle_id.bdfp_driver_id:
            self.backup_driver_id = self.backup_vehicle_id.bdfp_driver_id.id
        else:
            self.backup_driver_id = False

    def action_confirm_resolution(self):
        """
        REWRITTEN: Handles the new logic for separated requisition groups.
        """
        self.ensure_one()
        original_trip = self.original_trip_id
        incident = self.incident_id
        # lines_to_remove = original_trip.trip_requisition_ids.filtered(
        #     lambda line: line.requisition_id in self.requisition_to_release_ids
        # )
        # if lines_to_remove:
        #     lines_to_remove.unlink()

        backup_trip = None
        if self.uncollected_requisition_ids:
            if self.resolution_option == 'create_new':
                if not self.backup_vehicle_id:
                    raise UserError(
                        _("Please select a Backup Vehicle to create a new trip for the uncollected requisitions."))
                new_trip_lines = [(0, 0, {'requisition_id': req.id}) for req in self.uncollected_requisition_ids]
                backup_trip = self.env['fleet.trip'].create({
                    'trip_requisition_ids': new_trip_lines,
                    'vehicle_id': self.backup_vehicle_id.id,
                    'driver_id': self.backup_driver_id.id,
                    'start_location_id': original_trip.start_location_id.id,
                    'ending_location_id': original_trip.ending_location_id.id,
                    'state': 'draft', 'created_from_incident_id': incident.id,
                })

            elif self.resolution_option == 'extend_existing':
                if not self.target_trip_id:
                    raise UserError(_("Please select an existing trip to extend."))
                new_lines_vals = [
                    {'requisition_id': req.id, 'trip_id': self.target_trip_id.id}
                    for req in self.uncollected_requisition_ids
                ]
                self.env['trip.requisition.line'].create(new_lines_vals)
            else:
                original_trip.action_abort_trip()
                original_trip.message_post(body=f"This Trip aborted due to incident: {incident.name}")
                # self.requisition_to_release_ids.milk_transfer_ids.action_cancel_stock_transfer()
                for req in self.requisition_to_release_ids:
                    req.message_post(body=f"Trip{original_trip.name} of Requisition is Cancelled due to incident: {incident.name}")
                    # req.write({'state':'confirmed'})
                for challan in original_trip.milk_transfer_ids:
                    challan.message_post(body=f"Cancelled due to incident: {incident.name}")
                    # challan.write({'trip_id':None,'overall_transfer_state':'cancel'})
                    challan.action_cancel_stock_transfer()
        else:
            original_trip.action_abort_trip()
            original_trip.message_post(body=f"This Trip aborted due to incident: {incident.name}")
                # self.requisition_to_release_ids.milk_transfer_ids.message_post(body=f"Cancelled due to incident: {incident.name}")
                # self.requisition_to_release_ids.milk_transfer_ids.write({'trip_id':None,'overall_transfer_state':'cancel'})
                # self.requisition_to_release_ids.message_post(body=f"Transfers are Cancelled due to incident: {incident.name}")
                # # self.requisition_to_release_ids.milk_transfer_ids.write({'trip_id':None,'overall_transfer_state':'cancel'})

        # --- Step 1: Handle the collected milk (if any) ---



        # if self.has_transferred_reqs:
        #     # if self.resolution_option == 'cancel_only' and self.milk_action != 'abandon':
        #     #     raise UserError(
        #     #         _("Please select 'Abandon' for milk action when using 'Cancel Only' resolution option."))
        #     if self.milk_action == 'transfer':
        #         if not self.milk_transfer_line_ids:
        #             raise UserError(_("Please define at least one milk transfer line or choose to abandon the milk."))
        #         if backup_trip:
        #             self._perform_milk_transfer(backup_trip)
        #         elif self.resolution_option == 'extend_existing':
        #             self._perform_milk_transfer(self.target_trip_id)
        #
        #         # These requisitions are now considered done. We can optionally change their state.
        #         # self.transferred_requisition_ids.write({'state': 'done'})
        #     elif self.milk_action == 'abandon':
        #         # Log the abandonment and update vehicle capacity
        #         abandon_qty = sum(self.transferred_requisition_ids.mapped('quantity'))
        #         incident.message_post(body=_(
        #             "<b>Milk Abandoned:</b> %.2fL of milk from %d requisitions was abandoned due to the incident.") % (
        #                                        abandon_qty, len(self.transferred_requisition_ids)))

                # Here you might want to zero out the vehicle's occupied capacity
                # original_trip.vehicle_id.write({'fc_occupied': 0, 'mc_occupied': 0, 'rc_occupied': 0})

        # --- Step 2: Unlink all affected requisitions from the original trip ---


        # --- Step 3: Handle the uncollected requisitions ---


        # --- Step 4: Finalize and log ---
        # original_trip.action_abort_trip()
        # original_trip.message_post(body=_("This trip was aborted due to incident: <b>%s</b>.") % incident.name)
        incident.write({
            'state': 'resolved', 'resolution_date': fields.Datetime.now(),
            'reason': self.resolution_notes,  # Use a consistent field
            'backup_vehicle_id': self.backup_vehicle_id.id,
            'backup_trip_id': backup_trip.id if backup_trip else False,
        })
        target_message_trip = backup_trip or self.target_trip_id
        if target_message_trip:
            target_message_trip.message_post(
                body=_(
                    "Uncollected requisitions were added to this trip from Trip <b>%s</b> due to incident <b>%s</b>.") % (
                         original_trip.name, incident.name))

        if backup_trip:
            return {'name': _('Backup Trip'), 'type': 'ir.actions.act_window', 'res_model': 'fleet.trip',
                    'view_mode': 'form', 'res_id': backup_trip.id, 'target': 'current'}
        return {'type': 'ir.actions.act_window_close'}
