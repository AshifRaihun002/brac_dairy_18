
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

class MilkUnloading(models.Model):
    """
    Manages the entire milk unloading process for a single trip.
    This record is created when a QC-approved tanker is ready for unloading.
    """
    _name = 'milk.unloading'
    _description = 'Milk Unloading Process'
    _order = 'create_date desc'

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
    silo_id = fields.Many2one('silo.management', string="Destination Silo", required=True)

    # Related fields to help the user choose a silo (Step 4.4.2)
    silo_capacity = fields.Float(related='silo_id.capacity_kgs', string="Silo Capacity (Kgs)")
    silo_available_space = fields.Float(related='silo_id.available_space_kgs', string="Silo Available Space (Kgs)")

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