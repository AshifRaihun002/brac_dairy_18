# -*- coding: utf-8 -*-
from email.policy import default

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import logging

_logger = logging.getLogger(__name__)


class InheritFleetTrip(models.Model):
    _inherit = 'fleet.trip'
    weight_management_id = fields.Many2one('weight.management', string='Weight Management')


class LineOfWeightLog(models.Model):
    _name = 'weight.log.line'
    # Updated description for clarity
    _description = 'Tare Weight Log Entry'
    _order = 'id asc'
    name = fields.Char(string="Name", copy=False, default='New')

    @api.model_create_multi
    def create(self, val_lists):
        for vals in val_lists:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('weight.log.line.sequence') or 'New'
        return super(LineOfWeightLog, self).create(val_lists)

    weight_management_id = fields.Many2one('weight.management', string="Weight Management", ondelete='cascade',
                                           )

    # --- REMOVED weight_type field and its compute/constrains methods ---
    # All lines are now implicitly 'tare' weights.

    # Fields from the process descriptions
    weight_kgs = fields.Float(string="Weight (Kgs)")
    weight_time = fields.Datetime(string="Weight Time", default=fields.Datetime.now)

    # IoT related fields
    capture_method = fields.Selection([
        ('auto', 'Automatic'),
        ('manual', 'Manual'),
    ], string="Capture Method", default='manual')

    # This field is to make the weight read-only after automatic capture
    # is_readonly = fields.Boolean(compute='_compute_is_readonly')
    #
    # @api.depends('capture_method')
    # def _compute_is_readonly(self):
    #     for record in self:
    #         record.is_readonly = record.capture_method == 'auto'


class InheritMilkTransfer(models.Model):
    _inherit = 'milk.transfer'

    weight_management_id = fields.Many2one('weight.management', string='Weight Management')


class WeightManagement(models.Model):
    _name = 'weight.management'
    _description = 'Weight Management for Tankers'
    _order = 'create_date desc'
    _rec_name = 'name'
    
    @api.model
    def _valid_field_parameter(self, field, name):
        # Allow 'tracking' parameter for state field
        if name == 'tracking' and field.name == 'state':
            return True
        return super()._valid_field_parameter(field, name)

    name = fields.Char(default='New', copy=False, string='Name')

    # General Information (from Process 4.2 & 4.5)
    trip_id = fields.Many2one('fleet.trip', string="Current Trip")
    movement_type = fields.Selection(string='Movement Type', related='trip_id.movement_type', store=True)
    challan_ids = fields.One2many('milk.transfer', 'weight_management_id', string="Challans",
                                  compute='_compute_challan_ids')

    state = fields.Selection([
        ('in_gross_weight', 'Gross Weight'),
        ('in_tare_weight', 'Tare Weight'),
        ('done', 'Done'),
    ], string='Status', default='in_gross_weight', readonly=True, tracking=True)

    def action_confirm_gross_weight(self):
        for rec in self:
            if not rec.gross_weight>0:
                raise UserError(_("Gross weight must be greater than 0."))

            rec.state = 'in_tare_weight'
            rec.trip_id.state = 'awaiting_qc'

    def action_confirm_tare_weight(self):
        # will enhance while unloading
        for rec in self:
            if not rec.total_tare_weight>0:
                raise UserError(_("Tare weight must be greater than 0."))
            rec.state = 'done'

    @api.depends('trip_id')
    def _compute_challan_ids(self):
        for rec in self:
            # rec.challan_ids = [6, 0, rec.trip_id.milk_transfer_ids.ids]
            if rec.challan_ids:
                rec.challan_ids = [[6, 0, []]]
            rec.challan_ids = rec.trip_id.milk_transfer_ids.ids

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
    dispatch_weight = fields.Float(string="Dispatch Weight (Kgs)", readonly=True,
                                   help="Weight from the dispatching location/challan.")

    # --- UPDATED FIELDS ---
    # Weight Information
    # This is now a direct input field.
    gross_weight = fields.Float(string="Gross Weight (Kgs)")

    # This is computed from the lines below.
    total_tare_weight = fields.Float(string="Current Tare Weight (Kgs)", store=True,
                                     compute='_compute_total_tare_weight',
                                     readonly=True)

    # This is computed from the two fields above.
    net_weight = fields.Float(string="Net Weight (Kgs)", compute='_compute_net_weight', store=True, readonly=True)

    dc_weight = fields.Float(string="DC Weight (Kgs)", compute='_compute_dc_weight', store=True)

    @api.depends('gross_weight', 'total_tare_weight', 'trip_id')
    def _compute_dc_weight(self):
        for rec in self:
            if rec.trip_id and rec.trip_id.milk_transfer_ids:
                rec.dc_weight = sum(rec.trip_id.milk_transfer_ids.mapped('chilling_center_qty_kg'))
                tolerance = self.env['ir.config_parameter'].sudo().get_param('milk_receipt.weight_tolerance')
                # if abs(rec.dc_weight - rec.net_weight) > float(tolerance):
                #     raise UserError(_("DC Weight and Net Weight are not equal. Please check the values."))

    # Relational Field for Tare Weights
    weight_log_line_ids = fields.One2many('weight.log.line', 'weight_management_id', string="Tare Weight Logs")


    @api.model_create_multi
    def create(self, val_lists):
        for vals in val_lists:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('weight.management.sequence') or 'New'
        return super(WeightManagement, self).create(val_lists)

    # --- NEW, SIMPLIFIED COMPUTED METHOD for Tare Weight ---
    @api.depends('weight_log_line_ids.weight_kgs')
    def _compute_total_tare_weight(self):
        """
        Calculates the sum of all tare weights from the log lines.
        """
        for record in self:
            if record.weight_log_line_ids:
                record.total_tare_weight = sum(line.weight_kgs for line in record.weight_log_line_ids[-1])
            else:
                record.total_tare_weight=0
    # --- UPDATED COMPUTED METHOD for Net Weight ---
    @api.depends('gross_weight', 'total_tare_weight')
    def _compute_net_weight(self):
        """
        Calculates the net weight based on the manual gross weight and computed tare weight.
        """
        for record in self:
            record.net_weight = record.gross_weight - record.total_tare_weight

    # --- UPDATED VALIDATION CONSTRAINT ---
    @api.constrains('gross_weight', 'total_tare_weight')
    def _check_total_tare_vs_gross_weight(self):
        """
        Ensures that the total tare weight does not exceed the gross weight.
        """
        for record in self:
            # Perform the check if a gross weight has been entered
            if record.gross_weight > 0 and record.total_tare_weight > record.gross_weight:
                raise ValidationError(
                    _("Validation Error: The sum of tare weights (%.2f Kgs) cannot be greater than the gross weight (%.2f Kgs) for vehicle %s.") %
                    (record.total_tare_weight, record.gross_weight, record.vehicle_id.name or '')
                )

    def action_confirm_cip(self):
        self.write({'state': 'done'})
