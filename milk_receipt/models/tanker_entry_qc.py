# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class InheritMilkTransfer(models.Model):
    _inherit = 'milk.transfer'

    qc_id = fields.Many2one('weight.management', string='Quality Check')

    fc_fat_factory_percent = fields.Float(string="FC Fat Factory (%)")
    fc_clr_factory = fields.Float(string="FC CLR Factory")
    fc_snf_factory_percent = fields.Float(string="FC SNF Factory (%)",
                                          store=True)

    mc_fat_factory_percent = fields.Float(string="MC Fat Factory (%)")
    mc_clr_factory = fields.Float(string="MC CLR Factory")
    mc_snf_factory_percent = fields.Float(string="MC SNF Factory (%)",
                                          store=True)
    rc_fat_factory_percent = fields.Float(string="RC Fat Factory (%)")
    rc_clr_factory = fields.Float(string="RC CLR Factory")
    rc_snf_factory_percent = fields.Float(string="RC SNF Factory (%)",
                                          store=True)


    #chamber_fc_quantity_ltr
    #chamber_fc_quantity_ltr
    #chamber_fc_quantity_ltr


    # @api.depends('fat_factory_percent', 'clr_factory')
    # def _compute_snf_factory_percent(self):
    #     """Calculate SNF chilling percentage using the formula: snf = (fat / 5.0) + (clr / 4.0) + 0.14"""
    #     for record in self:
    #         if record.fat_factory_percent and record.clr_factory:
    #             record.snf_factory_percent = (record.fat_factory_percent / 5.0) + (record.clr_factory / 4.0) + 0.14
    #         else:
    #             record.snf_factory_percent = 0.0


class MilkQCCheck(models.Model):
    """
    This model handles the Quality Control (QC) process for milk tankers
    upon their arrival at the factory. It captures test results for each
    chamber and validates them against predefined standards.
    """
    _name = 'milk.qc.check'
    _description = 'Milk Quality Control Check'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'qc_datetime desc'

    # --- General Information ---
    name = fields.Char(string='QC Reference', default='New', copy=False)
    trip_id = fields.Many2one('fleet.trip', string='Trip', required=True,
                              domain="[('state', '=', 'awaiting_qc')]", tracking=True)
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle No.', related='trip_id.vehicle_id', store=True,
                                 )
    chemist_id = fields.Many2one('hr.employee', string='Chemist Name', tracking=True)
    dispatch_datetime = fields.Datetime(string='Dispatch Datetime', related='trip_id.factory_gate_out_time',
                                        )
    qc_datetime = fields.Datetime(string='QC Date time', default=fields.Datetime.now, required=True, tracking=True)
    challan_ids = fields.One2many('milk.transfer', 'qc_id', string="Challans",
                                  compute='_compute_challan_ids')

    @api.depends('trip_id')
    def _compute_challan_ids(self):
        for rec in self:
            # rec.challan_ids = [6, 0, rec.trip_id.milk_transfer_ids.ids]
            if rec.challan_ids:
                rec.challan_ids = [[6, 0, []]]
            rec.challan_ids = rec.trip_id.milk_transfer_ids.ids

    purpose = fields.Selection(
        related='trip_id.movement_type',
        string='Purpose',
        store=True,

    )

    state = fields.Selection([
        ('draft', 'Draft'),
        ('in_progress', 'In Progress'),
        ('passed', 'Passed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', tracking=True)

    # This field is added as per your field description.
    # For better data normalization, consider moving this to the fleet.vehicle model.
    ownership_type = fields.Selection([
        ('company', 'Company'),
        ('party', 'Party'),
        ('supplier', 'Supplier')
    ], string='C/P/S', required=True, help="Indicates if the vehicle is Company, Party, or Supplier owned.")

    # --- First Chamber (FC) QC Fields ---
    fc_is_tested = fields.Boolean(string="Test FC?", default=False,
                                  help="Check this if the First Chamber contains milk and needs QC.")
    fc_seal_no = fields.Char(string="FC Seal No", related='vehicle_id.fc_current_lock_number', )
    fc_mbrt = fields.Integer(string="FC MBRT")
    fc_sp_gr = fields.Float(string="FC SP GR")
    fc_fat = fields.Float(string="FC Factory FAT %")
    fc_clr = fields.Float(string="FC Factory CLR")
    fc_snf = fields.Float(string="FC Factory SNF %", compute='_compute_snf', store=True)
    fc_acidity = fields.Float(string="FC Acidity %")
    fc_alcohol = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="FC Alcohol")
    fc_temp = fields.Float(string="FC Temp (°C)")
    fc_quantity = fields.Float(string="FC Quantity (Ltr)", related='vehicle_id.fc_occupied', )
    fc_sugar_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="FC Sugar Test")
    fc_salt_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="FC Salt Test")
    fc_result = fields.Selection([('pass', 'Pass'), ('fail', 'Fail')], string="FC Result", copy=False)

    # --- Middle Chamber (MC) QC Fields ---
    mc_is_tested = fields.Boolean(string="Test MC?", default=False,
                                  help="Check this if the Middle Chamber contains milk and needs QC.")
    mc_seal_no = fields.Char(string="MC Seal No", related='vehicle_id.mc_current_lock_number', )
    mc_mbrt = fields.Integer(string="MC MBRT")
    mc_sp_gr = fields.Float(string="MC SP GR")
    mc_fat = fields.Float(string="MC Factory FAT %")
    mc_clr = fields.Float(string="MC Factory CLR")
    mc_snf = fields.Float(string="MC Factory SNF %", compute='_compute_snf', store=True)
    mc_acidity = fields.Float(string="MC Acidity %")
    mc_alcohol = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="MC Alcohol")
    mc_temp = fields.Float(string="MC Temp (°C)")
    mc_quantity = fields.Float(string="MC Quantity (Ltr)", related='vehicle_id.mc_occupied', )
    mc_sugar_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="MC Sugar Test")
    mc_salt_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="MC Salt Test")
    mc_result = fields.Selection([('pass', 'Pass'), ('fail', 'Fail')], string="MC Result", copy=False)

    # --- Rear Chamber (RC) QC Fields ---
    rc_is_tested = fields.Boolean(string="Test RC?", default=False,
                                  help="Check this if the Rear Chamber contains milk and needs QC.")
    rc_seal_no = fields.Char(string="RC Seal No", related='vehicle_id.rc_current_lock_number', )
    rc_mbrt = fields.Integer(string="RC MBRT")
    rc_sp_gr = fields.Float(string="RC SP GR")
    rc_fat = fields.Float(string="RC Factory FAT %")
    rc_clr = fields.Float(string="RC Factory CLR")
    rc_snf = fields.Float(string="RC Factory SNF %", compute='_compute_snf', store=True)
    rc_acidity = fields.Float(string="RC Acidity %")
    rc_alcohol = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="RC Alcohol")
    rc_temp = fields.Float(string="RC Temp (°C)")
    rc_quantity = fields.Float(string="RC Quantity (Ltr)", related='vehicle_id.rc_occupied', )
    rc_sugar_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="RC Sugar Test")
    rc_salt_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="RC Salt Test")
    rc_result = fields.Selection([('pass', 'Pass'), ('fail', 'Fail')], string="RC Result", copy=False)

    def confirm_fc_qc(self):
        for rec in self:
            # 1. fc milk volume cc wise
            # 2. fc milk qty cc wise
            # 3. fc fat % cc wise
            # 4. fc total fat cc wise
            # 5. fc total fat
            # 6. fc CLR% cc wise
            # 7. fc  CLR  cc wise = cc CLr% * cc milk qty
            # 8. fc total CLR = sum(fc  CLR  cc wise)
            # 9. fc clr factory
            # 10. fc milk qty sum of cc
            # 11. factory total clr = fc clr factory * fc milk qty sum of cc (9*10)
            # 12. clr diff = factory total clr-fc total CLR 11-8
            # 13. cc wise clr diff =  clr diff* CC CLR/fc total CLR
            # 14. Adjusted cc clr = CC CLR - cc wise clr diff

            pass

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('milk.qc.check') or 'New'
        return super(MilkQCCheck, self).create(vals_list)

    @api.depends('fc_fat', 'fc_clr', 'mc_fat', 'mc_clr', 'rc_fat', 'rc_clr')
    def _compute_snf(self):
        """
        Calculates Solids-Not-Fat (SNF) based on Fat and CLR.
        Formula: SNF = (CLR / 4) + (FAT * 0.22) + 0.72
        """
        for rec in self:
            if rec.fc_clr > 0 and rec.fc_fat > 0:
                rec.fc_snf = (rec.fc_clr / 4) + (rec.fc_fat * 0.22) + 0.72
            else:
                rec.fc_snf = 0

            if rec.mc_clr > 0 and rec.mc_fat > 0:
                rec.mc_snf = (rec.mc_clr / 4) + (rec.mc_fat * 0.22) + 0.72
            else:
                rec.mc_snf = 0

            if rec.rc_clr > 0 and rec.rc_fat > 0:
                rec.rc_snf = (rec.rc_clr / 4) + (rec.rc_fat * 0.22) + 0.72
            else:
                rec.rc_snf = 0

    def _validate_chamber(self, chamber_prefix):
        """
        Generic validation logic for a single chamber.
        Checks property and adulteration test results against standards.

        Args:
            chamber_prefix (str): 'fc', 'mc', or 'rc'.

        Returns:
            bool: True if validation passes, False otherwise.
        """
        self.ensure_one()

        # --- Define Your SOP (Standard Operating Procedure) Rules Here ---
        # TODO: Move these values to System Parameters (ir.config_parameter)
        # or a dedicated SOP model for easier management.
        MIN_FAT = 3.5
        MAX_ACIDITY = 0.16
        MIN_SNF = 8.5

        fat = getattr(self, f'{chamber_prefix}_fat')
        acidity = getattr(self, f'{chamber_prefix}_acidity')
        snf = getattr(self, f'{chamber_prefix}_snf')
        alcohol = getattr(self, f'{chamber_prefix}_alcohol')
        sugar = getattr(self, f'{chamber_prefix}_sugar_test')
        salt = getattr(self, f'{chamber_prefix}_salt_test')

        # Property tests validation
        if not (fat >= MIN_FAT and acidity <= MAX_ACIDITY and snf >= MIN_SNF):
            return False

        # Adulteration tests validation
        if alcohol == 'positive' or sugar == 'positive' or salt == 'positive':
            return False

        return True

    def action_submit_qc(self):
        """
        Finalizes the QC inspection.
        - Validates all tested compartments.
        - Updates QC record and vehicle status.
        - Routes to "Reject Milk" process if any compartment fails.
        """
        for rec in self:
            if not rec.fc_is_tested and not rec.mc_is_tested and not rec.rc_is_tested:
                raise UserError(_("You must select at least one chamber to test."))

            overall_pass = True

            # Validate First Chamber if tested
            if rec.fc_is_tested:
                if rec._validate_chamber('fc'):
                    rec.fc_result = 'pass'
                else:
                    rec.fc_result = 'fail'
                    overall_pass = False

            # Validate Middle Chamber if tested
            if rec.mc_is_tested:
                if rec._validate_chamber('mc'):
                    rec.mc_result = 'pass'
                else:
                    rec.mc_result = 'fail'
                    overall_pass = False

            # Validate Rear Chamber if tested
            if rec.rc_is_tested:
                if rec._validate_chamber('rc'):
                    rec.rc_result = 'pass'
                else:
                    rec.rc_result = 'fail'
                    overall_pass = False

            if overall_pass:
                rec.state = 'passed'
                # Update the vehicle and trip status to move to the next stage
                rec.vehicle_id.state = 'awaiting_unloading'
                rec.trip_id.state = 'awaiting_unloading'
            else:
                rec.state = 'failed'
                # You can add logic here to trigger a "Rejected Milk" workflow
                # For now, we just mark the vehicle as unavailable for unloading
                rec.vehicle_id.state = 'unavailable'  # Assuming 'unavailable' is a state
                rec.trip_id.state = 'finished'  # Or another appropriate terminal state
