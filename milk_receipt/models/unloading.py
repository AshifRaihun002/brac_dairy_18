
import logging
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

class MilkUnloading(models.Model):
    """
    Manages the entire milk unloading process for a single trip.
    This record is created when a QC-approved tanker is ready for unloading.
    """
    _name = 'milk.unloading'
    _description = 'Milk Unloading Process'
    _order = 'create_date desc'
    
    @api.model
    def _valid_field_parameter(self, field, name):
        # Allow 'tracking' parameter for state field
        if name == 'tracking' and field.name == 'state':
            return True
        return super()._valid_field_parameter(field, name)

    name = fields.Char(default='New', copy=False, string='Unloading No.')
    # The domain ensures users can only select tankers ready for unloading.
    trip_id = fields.Many2one('fleet.trip', string="Trip", required=True,
                              domain="[('state', '=', 'awaiting_unload')]")
    weight_management_id = fields.Many2one('weight.management', string='Weight Management',
                                           related='trip_id.weight_management_id', store=True, readonly=True)
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle No', related='trip_id.vehicle_id', store=True,
                                 readonly=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('in_progress', 'In Progress'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
    ], string='Status', default='draft', tracking=True)

    unloading_line_ids = fields.One2many('milk.unloading.line', 'unloading_id', string="Compartment Details")
    total_unloaded_qty = fields.Float(string="Total Unloaded Qty (Kgs)", compute='_compute_total_unloaded_qty',
                                      store=True)

    @api.model_create_multi
    def create(self, val_lists):
        for vals in val_lists:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('milk.unloading.sequence') or 'New'
        return super(MilkUnloading, self).create(val_lists)

    @api.depends('unloading_line_ids.unloaded_qty_kgs')
    def _compute_total_unloaded_qty(self):
        for rec in self:
            rec.total_unloaded_qty = sum(line.unloaded_qty_kgs for line in rec.unloading_line_ids)

    def action_unload_cancel(self):
        """
        Cancel the milk unloading process.
        - Sets the state to 'cancel'
        - Returns the related trip to 'awaiting_unload' state if it was in progress
        - Can be called from any state except 'done'
        """
        for rec in self:
            if rec.state == 'done':
                raise UserError(_("Cannot cancel an unloading that is already completed."))
                
            # Update the unloading record state
            rec.state = 'cancel'
            
            # If the trip is in progress, return it to awaiting_unload state
            if rec.trip_id.state == 'in_progress':
                rec.trip_id.write({
                    'state': 'awaiting_unload',
                    'unloading_id': False
                })
            
            _logger.info(f"Milk unloading {rec.name} has been cancelled.")
        return True

    def action_confirm_unload(self):
        """
        This action finalizes the unloading process.
        - Updates DC quantities (Step 4.4.6)
        - Updates Silo inventory (Step 4.4.7)
        - Records the final tare weight
        - Moves the tanker to the next stage (Step 4.4.7)
        """
        self.ensure_one()
        if not self.unloading_line_ids:
            raise UserError(_("You must add at least one compartment line to unload."))

        # Step 4.4.6: Update DC Quantity
        if self.weight_management_id.challan_ids:
            # Here, we simply write the total unloaded quantity to the challans.
            # This logic could be enhanced to distribute the quantity if needed.
            self.weight_management_id.challan_ids.write({'factory_received_qty': self.total_unloaded_qty})

        # Step 4.4.7: Update Inventory for each silo
        for line in self.unloading_line_ids:
            if line.silo_id and line.unloaded_qty_kgs > 0:
                line.silo_id.current_stock_kgs += line.unloaded_qty_kgs

        # Record the final tare weight of the empty truck in the main weight management record
        last_weight = 0
        if self.unloading_line_ids:
            # The 'final_tare_weight' of the last unloaded compartment is the
            # final empty weight of the entire tanker.
            last_line = self.unloading_line_ids.sorted('id')[-1]
            last_weight = last_line.final_tare_weight

        if last_weight > 0 and self.weight_management_id:
            self.env['weight.log.line'].create({
                'weight_management_id': self.weight_management_id.id,
                'weight_kgs': last_weight,
            })
            # This will trigger the re-computation of `total_tare_weight` on weight.management

        # Step 4.4.7: Update the trip's status to move it to the next stage
        self.trip_id.state = 'awaiting_cip'
        
        # Update vehicle state to 'awaiting_cip'
        if self.vehicle_id and self.vehicle_id.fleet_body_type == 'tanker':
            self.vehicle_id.write({
                'state': 'awaiting_cip'
            })
            
            # Post message on vehicle
            self.vehicle_id.message_post(
                body="Unloading completed. Vehicle is now awaiting CIP (Cleaning-in-Progress).",
                subject="Awaiting CIP"
            )
        
        self.write({'state': 'done'})

        return True


class MilkUnloadingLine(models.Model):
    """
    Represents a single compartment being unloaded. It captures the
    tare weights before and after unloading for that specific compartment.
    """
    _name = 'milk.unloading.line'
    _description = 'Milk Unloading Line'
    _order = 'id asc'

    unloading_id = fields.Many2one('milk.unloading', string="Unloading Record", ondelete='cascade', required=True)
    # TODO: This should be linked to a compartment model or populated from the trip.
    # A simple character field is used here as a placeholder.
    compartment_name = fields.Char(string="Compartment", required=True)
    silo_id = fields.Many2one('silo.management', string="Destination Silo", required=False, check_company=True)

    # Related fields to help the user choose a silo (Step 4.4.2)
    silo_capacity = fields.Float(string="Silo Capacity (Kgs)", compute='_compute_silo_info', store=True, readonly=False)
    silo_available_space = fields.Float(string="Silo Available Space (Kgs)", compute='_compute_silo_info', store=True, readonly=False)
    
    @api.depends('silo_id')
    def _compute_silo_info(self):
        for line in self:
            if line.silo_id:
                line.silo_capacity = line.silo_id.capacity_kgs if hasattr(line.silo_id, 'capacity_kgs') else 0.0
                line.silo_available_space = line.silo_id.available_space_kgs if hasattr(line.silo_id, 'available_space_kgs') else 0.0
            else:
                line.silo_capacity = 0.0
                line.silo_available_space = 0.0

    # Step 4.4.3: Tare weight before unloading this compartment
    initial_tare_weight = fields.Float(string="Tare Weight (Before)")
    # Step 4.4.4: Tare weight after unloading this compartment
    final_tare_weight = fields.Float(string="Tare Weight (After)")

    unloaded_qty_kgs = fields.Float(string="Unloaded Qty (Kgs)", compute='_compute_unloaded_qty', store=True)

    @api.depends('initial_tare_weight', 'final_tare_weight')
    def _compute_unloaded_qty(self):
        for line in self:
            if line.initial_tare_weight > 0 and line.final_tare_weight > 0:
                line.unloaded_qty_kgs = line.initial_tare_weight - line.final_tare_weight
            else:
                line.unloaded_qty_kgs = 0.0

    @api.constrains('initial_tare_weight', 'final_tare_weight')
    def _check_weights(self):
        for line in self:
            if line.final_tare_weight > line.initial_tare_weight:
                raise ValidationError(_("The 'Tare Weight (After)' cannot be greater than the 'Tare Weight (Before)'."))