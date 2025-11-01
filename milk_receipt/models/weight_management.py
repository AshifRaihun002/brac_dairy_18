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
    _name = 'tare.weight.management'
    # Updated description for clarity
    _description = 'Tare Weight Log Entry'
    _order = 'id asc'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    name = fields.Char(string="Name", copy=False, default='New')

    @api.model_create_multi
    def create(self, val_lists):
        for vals in val_lists:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('tare.weight.management.sequence') or 'New'
        return super(LineOfWeightLog, self).create(val_lists)

    weight_management_id = fields.Many2one('weight.management', string="Weight Management", ondelete='cascade',
                                           )
    is_partial_unloading = fields.Boolean(string="Partial Unloading", default=False)
    # --- REMOVED weight_type field and its compute/constrains methods ---
    # All lines are now implicitly 'tare' weights.
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
    ], string='Status', default='draft', readonly=True, tracking=True)

    compartment_fc = fields.Boolean(string="FC", default=False)
    compartment_mc = fields.Boolean(string="MC", default=False)
    compartment_rc = fields.Boolean(string="RC", default=False)

    def _get_challans(self, compartments):
        self.ensure_one()
        challans = []
        challan_qty = 0
        for cmpt in compartments:
            if cmpt == 'fc':
                fc_challans = self.weight_management_id.challan_ids.filtered(lambda x: x.chamber_fc_quantity_ltr > 0)
                for fc_ch in fc_challans:
                    challans.append({'challan': fc_ch, 'cc_qty': fc_ch.chamber_fc_quantity_ltr})
                    challan_qty += fc_ch.chamber_fc_quantity_ltr
            elif cmpt == 'mc':
                mc_challans = self.weight_management_id.challan_ids.filtered(lambda x: x.chamber_mc_quantity_ltr > 0)
                for mc_ch in mc_challans:
                    challans.append({'challan': mc_ch, 'cc_qty': mc_ch.chamber_mc_quantity_ltr})
                    challan_qty += mc_ch.chamber_mc_quantity_ltr
            elif cmpt == 'rc':
                rc_challans = self.weight_management_id.challan_ids.filtered(lambda x: x.chamber_rc_quantity_ltr > 0)
                for rc_ch in rc_challans:
                    challans.append({'challan': rc_ch, 'cc_qty': rc_ch.chamber_rc_quantity_ltr})
                    challan_qty += rc_ch.chamber_rc_quantity_ltr
        return challans, challan_qty

    def calculate_challans_adjusted_weight(self):
        for rec in self:
            unloading_compartments = ('fc' if rec.compartment_fc else '') + ('mc' if rec.compartment_mc else '') + (
                'rc' if rec.compartment_rc else '')
            compartment_challans, challans_weight = rec._get_challans(unloading_compartments)

            # challans_weight = sum(challans_weight for challans_weight in compartment_challans.values())
            capture_weight = rec.weight_management_id.gross_weight - rec.weight_kgs
            ##capture_weight to liter
            capture_weight_ltr = capture_weight / 1.027

            weight_difference = challans_weight - capture_weight_ltr
            weight_difference_factor = weight_difference / challans_weight
            # for challan in compartment_challans:
            #     challan['challan'].chamber_fc_quantity_ltr = challan['cc_qty'] * (1 + weight_difference_factor)
            #     challan['challan'].chamber_mc_quantity_ltr = challan['cc_qty'] * (1 + weight_difference_factor)
            #     challan['challan'].chamber_rc_quantity_ltr = challan['cc_qty'] * (1 + weight_difference_factor)
            #
            for challan in compartment_challans:
                challan['factory_qty'] = challan['cc_qty'] * (1 + weight_difference_factor)

    def action_confirm_tare_weight(self):
        for rec in self:
            rec.state = 'confirm'

    # Fields from the process descriptions
    weight_kgs = fields.Float(string="Tare Weight (Kgs)")
    net_weight_kgs = fields.Float(string="Net Weight (Kgs)", compute='_compute_net_weight_kgs')

    @api.depends('weight_kgs', 'weight_management_id.gross_weight')
    def _compute_net_weight_kgs(self):
        for rec in self:
            rec.net_weight_kgs = rec.weight_management_id.gross_weight - rec.weight_kgs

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

    factory_fc_qty_kg = fields.Float(string="Factory FC Qty (Kg)")
    factory_mc_qty_kg = fields.Float(string="Factory MC Qty (Kg)")
    factory_rc_qty_kg = fields.Float(string="Factory RC Qty (Kg)")


class WeightManagement(models.Model):
    _name = 'weight.management'
    _description = 'Weight Management for Tankers'
    _order = 'create_date desc'
    _rec_name = 'name'
    _inherit = ["mail.thread", "mail.activity.mixin"]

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
    qc_id = fields.Many2one('milk.qc.check', string="Factory QC", related='trip_id.factory_qc_id')
    state = fields.Selection([
        ('in_gross_weight', 'Gross Weight'),
        ('in_tare_weight', 'Tare Weight'),
        ('done', 'Done'),
    ], string='Status', default='in_gross_weight', readonly=True, tracking=True)

    def action_confirm_gross_weight(self):
        for rec in self:
            if not rec.gross_weight > 0:
                raise UserError(_("Gross weight must be greater than 0."))

            rec.state = 'done'
            rec.trip_id.state = 'awaiting_qc'
            rec.trip_id.weight_management_id = rec.id

    # def action_confirm_tare_weight(self):
    #     # will enhance while unloading
    #     for rec in self:
    #         if not rec.total_tare_weight > 0:
    #             raise UserError(_("Tare weight must be greater than 0."))
    #         rec.state = 'done'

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
    dispatch_weight = fields.Float(string="Dispatch Quantity (Lts)", readonly=True, compute='_compute_challan_details',
                                   help="Weight from the dispatching location/challan.")
    is_fc_filled = fields.Boolean(string="FC Filled", default=False, compute='_compute_challan_details')
    is_mc_filled = fields.Boolean(string="MC Filled", default=False, compute='_compute_challan_details')
    is_rc_filled = fields.Boolean(string="RC Filled", default=False, compute='_compute_challan_details')

    def _compute_challan_details(self):
        for rec in self:
            if rec.challan_ids:
                rec.dispatch_weight = sum(rec.challan_ids.mapped('chilling_center_qty_ltr'))
                rec.is_fc_filled = any(rec.challan_ids.mapped('chamber_fc_quantity_ltr'))
                rec.is_mc_filled = any(rec.challan_ids.mapped('chamber_mc_quantity_ltr'))
                rec.is_rc_filled = any(rec.challan_ids.mapped('chamber_rc_quantity_ltr'))

    # --- UPDATED FIELDS ---
    # Weight Information
    # This is now a direct input field.
    is_fully_unloaded = fields.Boolean(string="Fully Unloaded", default=False)
    gross_weight = fields.Float(string="Gross Weight (Kgs)")

    # This is computed from the lines below.
    total_tare_weight = fields.Float(string="Current Tare Weight (Kgs)",
                                     compute='_compute_total_tare_weight')

    # This is computed from the two fields above.
    net_weight = fields.Float(string="Net Weight (Kgs)", compute='_compute_net_weight')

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
    weight_log_line_ids = fields.One2many('tare.weight.management', 'weight_management_id', string="Tare Weights")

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
                # record.total_tare_weight = sum(line.weight_kgs for line in record.weight_log_line_ids[-1])
                record.total_tare_weight = record.weight_log_line_ids.sorted(key=lambda x: x.weight_time)[-1].weight_kgs
            else:
                record.total_tare_weight = record.gross_weight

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
