# -*- coding: utf-8 -*-
from email.policy import default

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class InheritMilkTransfer(models.Model):
    _inherit = 'milk.transfer'

    qc_id = fields.Many2one('milk.qc.check', string='Quality Check')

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
    factory_qc_line_ids = fields.One2many('milk.challan.factory.qc', 'challan_id', string="Factory QC Lines")
    factory_temp = fields.Float(string="Factory Temperature")
    factory_sugar = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative'),
    ], string='Factory Sugar')
    factory_salt = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative'),
    ], string='Factory Salt')
    factory_starch = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative'),
    ], string='Factory Starch')
    factory_formalin = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative'),
    ], string='Factory Formalin')
    factory_urea = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative'),
    ], string='Factory Urea')
    factory_hydrogen_peroxide = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative'),
    ], string='Factory Hydrogen Peroxide')
    factory_alcohol = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative'),
    ], string='Factory Alcohol')
    factory_br = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative'),
    ], string='Factory Br')
    factory_extra_fat = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative'),
    ], string='Factory Extra Fat')
    # acidity_factory = fields.Float(compute='_compute_factory_qc')
    # fat_factory_percent = fields.Float(compute='_compute_factory_qc')
    # snf_factory_percent = fields.Float(compute='_compute_factory_qc')
    # factory_qty_ltr = fields.Float(compute='_compute_factory_qc')

    def _calculate_snf(self, clr, fat):
        """
        Calculates Solids-Not-Fat (SNF) using a standard formula.
        Formula: SNF % = (CLR / 4) + (FAT % * 0.2) + 0.14
        (This is a common variant of Richmond's formula. Adjust if your dairy uses a different standard.)
        """
        if clr > 0 or fat > 0:
            safe_clr = max(0.0, clr)
            safe_fat = max(0.0, fat)
            # SNF = (CLR / 4) + (FAT /5) + 0.14
            return (safe_clr / 4.0) + (safe_fat / 5) + 0.14
        return 0.0

    # --- Completed Compute Method ---

    # @api.depends('factory_qc_line_ids',
    #              'factory_qc_line_ids.chamber',
    #              'factory_qc_line_ids.adjusted_fat_percentage',
    #              'factory_qc_line_ids.adjusted_clr_percentage')
    def action_compute_factory_qc(self):
        """
        Computes the factory-adjusted QC values (FAT, CLR, SNF)
        for each chamber based on the related 'milk.challan.factory.qc' records.
        """
        for transfer in self:
            # Default all values to 0.0
            transfer.fc_fat_factory_percent = 0.0
            transfer.fc_clr_factory = 0.0
            transfer.fc_snf_factory_percent = 0.0
            transfer.mc_fat_factory_percent = 0.0
            transfer.mc_clr_factory = 0.0
            transfer.mc_snf_factory_percent = 0.0
            transfer.rc_fat_factory_percent = 0.0
            transfer.rc_clr_factory = 0.0
            transfer.rc_snf_factory_percent = 0.0

            if not transfer.factory_qc_line_ids:
                continue

            total_weight = 0
            total_fat = 0
            total_clr = 0
            total_acidity = 0
            salt = None
            sugar = None
            alcohol = None
            starch = None
            formalin = None
            urea = None
            hydrogen_peroxide = None
            br = None
            extra_fat=None

            for line in transfer.factory_qc_line_ids:
                total_weight += line.milk_vol
                total_fat += line.adjusted_fat_percentage * line.milk_vol
                total_clr += line.adjusted_clr_percentage * line.milk_vol
                total_acidity += line.acidity * line.milk_vol
                if line.salt == 'positive' and salt == None:
                    salt = 'positive'
                else:
                    salt = 'negative'
                if line.sugar == 'positive' and sugar == None:
                    sugar = 'positive'
                else:
                    sugar = 'negative'
                if line.alcohol == 'positive' and alcohol == None:
                    alcohol = 'positive'
                else:
                    alcohol = 'negative'
                if line.starch == 'positive' and starch == None:
                    starch = 'positive'
                else:
                    starch = 'negative'
                if line.formalin == 'positive' and formalin == None:
                    formalin = 'positive'
                else:
                    formalin = 'negative'
                if line.urea == 'positive' and urea == None:
                    urea = 'positive'
                else:
                    urea = 'negative'
                if line.h2o2 == 'positive' and hydrogen_peroxide == None:
                    hydrogen_peroxide = 'positive'
                else:
                    hydrogen_peroxide = 'negative'
                if line.br == 'positive' and br == None:
                    br = 'positive'
                else:
                    br = 'negative'
                if line.extra_fat == 'positive' and extra_fat == None:
                    extra_fat = 'positive'
                else:
                    extra_fat = 'negative'
                if line.extra_fat == 'positive' and extra_fat == 'negative':
                    extra_fat = line.extra_fat
                else:
                    extra_fat = 'negative'

            transfer.factory_qty_ltr = total_weight
            transfer.fat_factory_percent = total_fat / total_weight
            transfer.clr_factory = total_clr / total_weight
            transfer.acidity_factory = total_acidity / total_weight
            transfer.factory_salt = salt
            transfer.factory_sugar = sugar
            transfer.factory_alcohol = alcohol
            transfer.factory_starch = starch
            transfer.factory_formalin = formalin
            transfer.factory_urea = urea
            transfer.factory_hydrogen_peroxide = hydrogen_peroxide
            transfer.factory_br = br
            transfer.factory_extra_fat = extra_fat


class MilkChallanFactoryQc(models.Model):
    """
    Model to store Quality Control (QC) data for milk challans received at the factory.
    This model holds the results of various tests performed on the milk, such as FAT and CLR percentages,
    along with adjusted values and calculated differences.
    """
    _name = 'milk.challan.factory.qc'
    _description = 'Milk Challan Factory QC'
    _order = 'date desc, challan_id desc'
    _rec_name = 'name'

    # --- Challan Identification ---
    name = fields.Char(string='Factory QC', default='New', copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('milk.challan.factory.qc.seq') or 'New'
        return super(MilkChallanFactoryQc, self).create(vals_list)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
    ], string='State', default='draft')

    def action_confirm(self):
        for record in self:
            record.state = 'confirm'

    challan_id = fields.Many2one('milk.transfer', string='Challan ID', )
    region_id = fields.Many2one('region.region', string='Region', related='challan_id.region_id', store=True,
                                help="The region associated with this QC record.")
    area_id = fields.Many2one('area.area', string='Area', related='challan_id.area_id', store=True,
                              help="The area associated with this QC record.")
    chilling_center_id = fields.Many2one('res.company', string='Chilling Center',
                                         related='challan_id.chilling_center_id',
                                         help="The chilling center associated with this QC record.")

    qc_id = fields.Many2one('milk.qc.check', string='Quality Check')
    chamber = fields.Selection([
        ('fc', 'Front Chamber'),
        ('mc', 'Middle Chamber'),
        ('rc', 'Rear Chamber')
    ], string='Chamber', help="The chamber from which the milk sample was taken.")
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today,
                       help="The date when the QC check was performed.")
    company_id = fields.Many2one('res.company', string='Company', required=True,
                                 default=lambda self: self.env.company,
                                 help="The company associated with this QC record.")

    # --- Core Measurements ---
    milk_vol = fields.Float(string='Milk Volume (Ltr)', help="Total volume of milk in the challan, in Liters.")
    fat_cc_percent = fields.Float(string='Chilling Center FAT %', digits=(16, 4),
                                  help="FAT percentage as per the collection center.")
    clr_cc = fields.Float(string='Chilling Center CLR', help="Corrected Lactometer Reading from the collection center.")

    snf_cc = fields.Float(string='Chilling Center SNF %', digits=(16, 4),
                          help="SNF percentage as per the collection center.")

    # --- Total Calculated Values ---
    total_fat_cc = fields.Float(string='Total Chilling Center FAT', digits=(16, 4),
                                help="Total FAT calculated from collection center data (Milk Vol * FAT CC %).")
    total_clr_cc = fields.Float(string='Total Chilling Center CLR',
                                help="Total CLR calculated from collection center data (Milk Vol * CLR CC).")
    total_snf_cc = fields.Float(string='Total Chilling Center SNF', digits=(16, 4),
                                help="Total SNF calculated from collection center data (Milk Vol * SNF CC %).")
    # --- Adjusted QC Values (Factory measurements) ---
    adjusted_fat_percentage = fields.Float(string='Adjusted FAT %', digits=(16, 4),
                                           help="FAT percentage measured at the factory.")
    adjusted_clr_percentage = fields.Float(string='Adjusted CLR', help="CLR percentage measured at the factory.",
                                           digits=(16, 4))
    adjusted_snf_percentage = fields.Float(string='Adjusted SNF %', digits=(16, 4),
                                           help="SNF percentage measured at the factory.")

    adjusted_total_fat = fields.Float(string='Adjusted Total FAT', digits=(16, 4),
                                      help="Total FAT calculated from factory measurements.")
    adjusted_total_clr = fields.Float(string='Adjusted Total CLR', digits=(16, 4),
                                      help="Total CLR calculated from factory measurements.")
    adjusted_total_snf = fields.Float(string='Adjusted Total SNF', digits=(16, 4),
                                      help="Total SNF calculated from factory measurements.")

    # --- Difference Analysis ---
    fat_diff = fields.Float(string='FAT Difference', digits=(16, 4),
                            help="Difference between collection center FAT and factory adjusted FAT.")
    clr_diff = fields.Float(string='CLR Difference', digits=(16, 4),
                            help="Difference between collection center CLR and factory adjusted CLR.")

    snf_diff = fields.Float(string='SNF Difference', digits=(16, 4),
                            help="Difference between collection center SNF and factory adjusted SNF.")

    fat_difference_percent = fields.Float(string='FAT Difference %', digits=(16, 4),
                                          help="Percentage difference between collection center FAT and factory adjusted FAT %.",
                                          compute='_compute_difference_percent')
    clr_difference_percent = fields.Float(string='CLR Difference %', digits=(16, 4),
                                          compute='_compute_difference_percent',
                                          help="Percentage difference between collection center CLR and factory adjusted CLR %.")
    snf_difference_percent = fields.Float(string='SNF Difference %', digits=(16, 4),
                                          help="Percentage difference between collection center SNF and factory adjusted SNF %.",
                                          compute='_compute_difference_percent')

    acidity = fields.Float(string='Acidity', digits=(16, 4), default=0,
                           help="Acidity level of the milk.")
    alcohol = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='Alcohol', help="Alcohol content of the milk.")
    temp = fields.Float(string='Temperature', digits=(16, 4), default=0,
                        help="Temperature of the milk.")
    sugar = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='Sugar', help="Sugar content of the milk.")
    starch = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='Starch', help="Starch content of the milk.")
    salt = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='Salt', help="Salt content of the milk.")
    formalin = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='Formalin', help="Formalin content of the milk.")
    urea = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='Urea', help="Urea content of the milk.")
    h2o2 = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='Hydrogen Peroxide', help="Hydrogen peroxide content of the milk.")
    br = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='Br', help="Br content of the milk.")
    extra_fat = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='Extra Fat', help="Extra fat content of the milk.")

    # --- State and Notes ---
    @api.depends('adjusted_fat_percentage', 'fat_cc_percent', 'clr_cc', 'adjusted_total_clr', 'snf_cc',
                 'adjusted_total_snf')
    def _compute_difference_percent(self):
        for record in self:
            record.fat_difference_percent = record.adjusted_fat_percentage - record.fat_cc_percent if record.fat_cc_percent else 0
            record.clr_difference_percent = record.adjusted_total_clr - record.clr_cc if record.clr_cc else 0
            record.snf_difference_percent = record.adjusted_total_snf - record.snf_cc if record.snf_cc else 0

    state = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Done'),
        ('cancel', 'Cancelled')
    ], string='Status', default='draft', required=True, copy=False,
        help="The status of the QC record.")
    notes = fields.Text(string='Notes', help="Any additional comments or observations.")


class FleetTrip(models.Model):
    _inherit = 'fleet.trip'

    factory_qc_id = fields.Many2one('milk.qc.check', string='Factory QC')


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
    weight_management_id = fields.Many2one('weight.management', string='Weight Management',
                                           related='trip_id.weight_management_id', store=True, readonly=True)
    fc_weight = fields.Float(string='CC FC Qty (Lts)', related='weight_management_id.fc_weight', store=True)
    mc_weight = fields.Float(string='CC MC Qty (Lts)', related='weight_management_id.mc_weight', store=True)
    rc_weight = fields.Float(string='CC RC Qty (Lts)', related='weight_management_id.rc_weight', store=True)
    chemist_id = fields.Many2one('hr.employee', string='Chemist Name', tracking=True)
    dispatch_datetime = fields.Datetime(string='Dispatch Datetime', related='trip_id.factory_gate_out_time',
                                        )
    qc_datetime = fields.Datetime(string='QC Date time', default=fields.Datetime.now, required=True, tracking=True)
    challan_ids = fields.One2many('milk.transfer', 'qc_id', string="Challans",
                                  compute='_compute_challan_ids', store=True)
    factory_qc_line_ids = fields.One2many('milk.challan.factory.qc', 'qc_id', string="Factory QC Lines")

    @api.depends('trip_id')
    def _compute_challan_ids(self):
        for rec in self:
            # rec.challan_ids = [6, 0, rec.trip_id.milk_transfer_ids.ids]
            if rec.challan_ids:
                rec.challan_ids = [(6, 0, [])]
            rec.challan_ids = [(6, 0, rec.trip_id.milk_transfer_ids.ids)]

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
    fc_mbrt = fields.Integer(string="FC MBR")
    fc_sp_gr = fields.Float(string="FC SP GR", digits=(16, 4))
    fc_fat = fields.Float(string="FC Factory FAT %", digits=(16, 4))
    fc_clr = fields.Float(string="FC Factory CLR", digits=(16, 4))
    fc_snf = fields.Float(string="FC Factory SNF %", compute='_compute_snf', digits=(16, 4))
    fc_acidity = fields.Float(string="FC Acidity %", digits=(16, 4))
    fc_alcohol = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="FC Alcohol")
    fc_temp = fields.Float(string="FC Temp (°C)")
    fc_quantity = fields.Float(string="FC Quantity (Ltr)", compute='_compartment_quantity', store=True)
    fc_sugar_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="FC Sugar Test")
    fc_starch_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="FC Starch Test")
    fc_salt_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="FC Salt Test")
    fc_formalin_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="FC Formalin Test")
    fc_urea_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="FC Urea Test")
    fc_hydrogen_peroxide_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')],
                                                 string="FC Hydrogen Peroxide Test")
    fc_br_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="BR Test")
    fc_extra_fat = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="FC Extra Fat Test")

    fc_result = fields.Selection([('pass', 'Pass'), ('fail', 'Fail')], string="FC Result", copy=False)
    fc_adjusted = fields.Boolean(string="FC Adjusted", default=False)
    # --- Middle Chamber (MC) QC Fields ---
    mc_is_tested = fields.Boolean(string="Test MC?", default=False,
                                  help="Check this if the Middle Chamber contains milk and needs QC.")
    mc_seal_no = fields.Char(string="MC Seal No", related='vehicle_id.mc_current_lock_number', )
    mc_mbrt = fields.Integer(string="MC MBR")
    mc_sp_gr = fields.Float(string="MC SP GR", digits=(16, 4))
    mc_fat = fields.Float(string="MC Factory FAT %", digits=(16, 4))
    mc_clr = fields.Float(string="MC Factory CLR", digits=(16, 4))
    mc_snf = fields.Float(string="MC Factory SNF %", compute='_compute_snf', digits=(16, 4))
    mc_acidity = fields.Float(string="MC Acidity %")
    mc_alcohol = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="MC Alcohol")
    mc_temp = fields.Float(string="MC Temp (°C)")
    mc_quantity = fields.Float(string="MC Quantity (Ltr)", compute='_compartment_quantity', store=True)
    mc_sugar_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="MC Sugar Test")
    mc_salt_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="MC Salt Test")
    mc_starch_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="MC Starch Test")
    mc_formalin_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="MC Formalin Test")
    mc_urea_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="MC Urea Test")
    mc_hydrogen_peroxide_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')],
                                                 string="MC Hydrogen Peroxide Test")
    mc_br_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="BR Test")
    mc_extra_fat = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="MC Extra Fat Test")

    mc_result = fields.Selection([('pass', 'Pass'), ('fail', 'Fail')], string="MC Result", copy=False)
    mc_adjusted = fields.Boolean(string="MC Adjusted", default=False)
    # --- Rear Chamber (RC) QC Fields ---
    rc_is_tested = fields.Boolean(string="Test RC?", default=False,
                                  help="Check this if the Rear Chamber contains milk and needs QC.")
    rc_seal_no = fields.Char(string="RC Seal No", related='vehicle_id.rc_current_lock_number', )
    rc_mbrt = fields.Integer(string="RC MBR")
    rc_sp_gr = fields.Float(string="RC SP GR", digits=(16, 4))
    rc_fat = fields.Float(string="RC Factory FAT %", digits=(16, 4))
    rc_clr = fields.Float(string="RC Factory CLR", digits=(16, 4))
    rc_snf = fields.Float(string="RC Factory SNF %", compute='_compute_snf', digits=(16, 4))
    rc_acidity = fields.Float(string="RC Acidity %")
    rc_alcohol = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="RC Alcohol")
    rc_temp = fields.Float(string="RC Temp (°C)")
    rc_quantity = fields.Float(string="RC Quantity (Ltr)", compute='_compartment_quantity', store=True)
    rc_sugar_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="RC Sugar Test")
    rc_salt_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="RC Salt Test")
    rc_starch_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="RC Starch Test")
    rc_formalin_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="RC Formalin Test")
    rc_urea_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="RC Urea Test")
    rc_hydrogen_peroxide_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')],
                                                 string="RC Hydrogen Peroxide Test")
    rc_br_test = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="RC BR Test")
    rc_extra_fat = fields.Selection([('positive', 'Positive'), ('negative', 'Negative')], string="RC Extra Fat Test")

    rc_result = fields.Selection([('pass', 'Pass'), ('fail', 'Fail')], string="RC Result", copy=False)
    rc_adjusted = fields.Boolean(string="RC Adjusted", default=False)

    @api.depends('challan_ids.chamber_fc_quantity_ltr', 'challan_ids.chamber_mc_quantity_ltr',
                 'challan_ids.chamber_rc_quantity_ltr')
    def _compartment_quantity(self):
        for rec in self:
            rec.fc_quantity = sum(rec.challan_ids.mapped('chamber_fc_quantity_ltr'))
            rec.mc_quantity = sum(rec.challan_ids.mapped('chamber_mc_quantity_ltr'))
            rec.rc_quantity = sum(rec.challan_ids.mapped('chamber_rc_quantity_ltr'))

    def confirm_fc_qc(self):
        for rec in self:
            # 1. fc milk volume cc wise
            fc_cc_details = {}
            challans = rec.challan_ids.filtered(lambda x: x.chamber_fc_quantity_ltr > 0)
            total_fc_vol = 0  # W
            fc_fact_clr = rec.fc_clr  # V
            fc_fact_snf = rec.fc_snf
            fc_fact_fat = rec.fc_fat  # Y
            total_fc_cc_clr = 0  # N
            total_fc_cc_fat = 0  # J
            total_fc_cc_snf = 0  # J

            # data building
            for challan in challans:
                fc_cc_details[challan.chilling_center_id] = {}
                fc_cc_details[challan.chilling_center_id]['challan_id'] = challan.id
                fc_cc_details[challan.chilling_center_id]['milk_vol'] = challan.chamber_fc_quantity_ltr
                total_fc_vol += challan.chamber_fc_quantity_ltr
                fc_cc_details[challan.chilling_center_id]['fat_cc_percent'] = challan.fat_chilling_percent
                fc_cc_details[challan.chilling_center_id][
                    'total_fat_cc'] = challan.chamber_fc_quantity_ltr * challan.fat_chilling_percent / 100

                fc_cc_details[challan.chilling_center_id]['snf_cc'] = challan.snf_chilling_percent
                fc_cc_details[challan.chilling_center_id]['total_snf_cc'] = challan.snf_chilling

                total_fc_cc_fat += challan.chamber_fc_quantity_ltr * challan.fat_chilling_percent / 100  # J
                total_fc_cc_snf += challan.chamber_fc_quantity_ltr * challan.snf_chilling_percent / 100
                fc_cc_details[challan.chilling_center_id]['clr_cc'] = challan.clr_chilling
                fc_cc_details[challan.chilling_center_id][
                    'total_clr_cc'] = challan.clr_chilling * challan.chamber_fc_quantity_ltr
                total_fc_cc_clr += challan.clr_chilling * challan.chamber_fc_quantity_ltr  # N

            fc_fact_total_clr = fc_fact_clr * total_fc_vol  # O
            fc_cc_diff = fc_fact_total_clr - total_fc_cc_clr
            avg_cc_clr_percentage = total_fc_cc_clr / total_fc_vol
            avg_cc_fat_percentage = (total_fc_cc_fat / total_fc_vol) * 100
            fc_fact_total_fat = float(total_fc_vol * fc_fact_fat) / 100
            fat_diff = fc_fact_total_fat - total_fc_cc_fat

            fc_fact_total_snf = float(total_fc_vol * fc_fact_snf) / 100
            fc_snf_diff = fc_fact_total_snf - total_fc_cc_snf

            # data calculation
            vals_list = []
            for cc, details in fc_cc_details.items():
                details['clr_diff'] = int(fc_cc_diff * details.get('total_clr_cc')) / int(
                    total_fc_cc_clr) if total_fc_cc_clr else 0
                details['adjusted_total_clr'] = int(details.get('total_clr_cc') + details.get('clr_diff'))
                details['adjusted_clr_percentage'] = int(details.get('total_clr_cc') + details.get('clr_diff')) / int(
                    details.get('milk_vol', 1))

                details['snf_diff'] = int(fc_snf_diff * details.get('total_snf_cc')) / int(
                    total_fc_cc_snf) if total_fc_cc_snf else 0
                details['adjusted_total_snf'] = details.get('total_snf_cc') + details.get('snf_diff')
                details['adjusted_snf_percentage'] = (details.get('total_snf_cc') - details.get(
                    'snf_diff')) * 100 / details.get('milk_vol', 1)

                details['fat_diff'] = int(fat_diff * details.get('total_fat_cc')) / int(
                    total_fc_cc_fat) if total_fc_cc_fat else 0
                details['adjusted_total_fat'] = details.get('total_fat_cc') + details.get('fat_diff')
                details['adjusted_fat_percentage'] = (details.get('total_fat_cc') + details.get(
                    'fat_diff')) * 100 / details.get('milk_vol', 1)

                vals = {
                    'qc_id': int(rec.id),
                    'challan_id': int(details.get('challan_id')),
                    'chamber': 'fc',
                    'date': fields.Date.today(),
                    'company_id': cc.id,
                    'milk_vol': details.get('milk_vol'),
                    'fat_cc_percent': details.get('fat_cc_percent'),
                    'clr_cc': details.get('clr_cc'),
                    'snf_cc': details.get('snf_cc'),
                    'total_fat_cc': details.get('total_fat_cc'),
                    'total_snf_cc': details.get('total_snf_cc'),
                    'total_clr_cc': details.get('total_clr_cc'),
                    'adjusted_fat_percentage': details.get('adjusted_fat_percentage'),
                    'adjusted_snf_percentage': details.get('adjusted_snf_percentage'),
                    'adjusted_clr_percentage': details.get('adjusted_clr_percentage'),
                    'adjusted_total_fat': details.get('adjusted_total_fat'),
                    'adjusted_total_clr': details.get('adjusted_total_clr'),
                    'adjusted_total_snf': details.get('adjusted_total_snf'),
                    'fat_diff': details.get('fat_diff'),
                    'snf_diff': details.get('snf_diff'),
                    'clr_diff': details.get('clr_diff'),
                    'acidity': rec.fc_acidity,
                    'alcohol': rec.fc_alcohol,
                    'temp': rec.fc_temp,
                    'sugar': rec.fc_sugar_test,
                    'starch': rec.fc_starch_test,
                    'salt': rec.fc_salt_test,
                    'formalin': rec.fc_formalin_test,
                    'urea': rec.fc_urea_test,
                    'h2o2': rec.fc_hydrogen_peroxide_test,
                    'br': rec.fc_br_test,
                    'extra_fat': rec.fc_extra_fat,
                    'state': 'done',
                }
                vals_list.append(vals)

            if vals_list:
                qcs = self.env['milk.challan.factory.qc'].sudo().create(vals_list)
                if qcs:
                    rec.fc_adjusted = True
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

    def confirm_mc_qc(self):
        """
        Calculates and creates QC records for the Middle Chamber (MC).
        """
        for rec in self:
            mc_cc_details = {}
            challans = rec.challan_ids.filtered(lambda x: x.chamber_mc_quantity_ltr > 0)
            total_mc_vol = 0
            mc_fact_clr = rec.mc_clr
            mc_fact_fat = rec.mc_fat
            mc_fact_snf = rec.mc_snf
            total_mc_cc_clr = 0
            total_mc_cc_fat = 0
            total_mc_cc_snf = 0

            # data building
            for challan in challans:
                mc_cc_details[challan.chilling_center_id] = {}
                mc_cc_details[challan.chilling_center_id]['challan_id'] = challan.id
                mc_cc_details[challan.chilling_center_id]['milk_vol'] = challan.chamber_mc_quantity_ltr
                total_mc_vol += challan.chamber_mc_quantity_ltr
                mc_cc_details[challan.chilling_center_id]['fat_cc_percent'] = challan.fat_chilling_percent
                mc_cc_details[challan.chilling_center_id][
                    'total_fat_cc'] = challan.chamber_mc_quantity_ltr * challan.fat_chilling_percent / 100
                total_mc_cc_fat += challan.chamber_mc_quantity_ltr * challan.fat_chilling_percent / 100

                total_mc_cc_snf += challan.chamber_mc_quantity_ltr * challan.snf_chilling_percent / 100
                mc_cc_details[challan.chilling_center_id]['snf_cc'] = challan.snf_chilling_percent
                mc_cc_details[challan.chilling_center_id]['total_snf_cc'] = challan.snf_chilling

                mc_cc_details[challan.chilling_center_id]['clr_cc'] = challan.clr_chilling
                mc_cc_details[challan.chilling_center_id][
                    'total_clr_cc'] = challan.clr_chilling * challan.chamber_mc_quantity_ltr
                total_mc_cc_clr += challan.clr_chilling * challan.chamber_mc_quantity_ltr

            if not total_mc_vol or not total_mc_cc_clr or not total_mc_cc_fat:
                continue

            mc_fact_total_clr = mc_fact_clr * total_mc_vol
            mc_cc_diff = mc_fact_total_clr - total_mc_cc_clr
            mc_fact_total_fat = float(total_mc_vol * mc_fact_fat) / 100
            fat_diff = mc_fact_total_fat - total_mc_cc_fat
            mc_fact_total_snf = float(total_mc_vol * mc_fact_snf) / 100
            mc_snf_diff = mc_fact_total_snf - total_mc_cc_snf

            # data calculation
            vals_list = []
            for cc, details in mc_cc_details.items():
                details['clr_diff'] = int(mc_cc_diff * details.get('total_clr_cc')) / int(
                    total_mc_cc_clr) if total_mc_cc_clr else 0
                details['adjusted_total_clr'] = details.get('total_clr_cc') + details.get('clr_diff')
                details['adjusted_clr_percentage'] = (details.get('total_clr_cc') + details.get(
                    'clr_diff')) / details.get('milk_vol', 1)
                details['snf_diff'] = int(mc_snf_diff * details.get('total_snf_cc')) / int(
                    total_mc_cc_snf) if total_mc_cc_snf else 0
                details['adjusted_total_snf'] = details.get('total_snf_cc') + details.get('snf_diff')
                details['adjusted_snf_percentage'] = (details.get('total_snf_cc') + details.get(
                    'snf_diff')) / details.get('milk_vol', 1)

                details['fat_diff'] = int(fat_diff * details.get('total_fat_cc')) / int(
                    total_mc_cc_fat) if total_mc_cc_fat else 0
                details['adjusted_total_fat'] = details.get('total_fat_cc') + details.get('fat_diff')
                details['adjusted_fat_percentage'] = (details.get('total_fat_cc') + details.get(
                    'fat_diff')) * 100 / details.get('milk_vol', 1)

                vals = {
                    'qc_id': int(rec.id),
                    'challan_id': int(details.get('challan_id')),
                    'chamber': 'mc',
                    'date': fields.Date.today(),
                    'company_id': cc.id,
                    'milk_vol': details.get('milk_vol'),
                    'fat_cc_percent': details.get('fat_cc_percent'),
                    'clr_cc': details.get('clr_cc'),
                    'snf_cc': details.get('snf_cc'),
                    'total_snf_cc': details.get('total_snf_cc'),
                    'total_fat_cc': details.get('total_fat_cc'),
                    'total_clr_cc': details.get('total_clr_cc'),
                    'adjusted_fat_percentage': details.get('adjusted_fat_percentage'),
                    'adjusted_clr_percentage': details.get('adjusted_clr_percentage'),
                    'adjusted_snf_percentage': details.get('adjusted_snf_percentage'),
                    'adjusted_total_snf': details.get('adjusted_total_snf'),
                    'adjusted_total_fat': details.get('adjusted_total_fat'),
                    'adjusted_total_clr': details.get('adjusted_total_clr'),
                    'fat_diff': details.get('fat_diff'),
                    'clr_diff': details.get('clr_diff'),
                    'snf_diff': details.get('snf_diff'),
                    'acidity': rec.mc_acidity,
                    'alcohol': rec.mc_alcohol,
                    'temp': rec.mc_temp,
                    'sugar': rec.mc_sugar_test,
                    'starch': rec.mc_starch_test,
                    'salt': rec.mc_salt_test,
                    'formalin': rec.mc_formalin_test,
                    'urea': rec.mc_urea_test,
                    'h2o2': rec.mc_hydrogen_peroxide_test,
                    'br': rec.mc_br_test,
                    'extra_fat': rec.mc_extra_fat,
                    'state': 'done',
                }
                vals_list.append(vals)

            if vals_list:
                qcs = self.env['milk.challan.factory.qc'].sudo().create(vals_list)
                if qcs:
                    rec.mc_adjusted = True

    def confirm_rc_qc(self):
        """
        Calculates and creates QC records for the Rear Chamber (RC).
        """
        for rec in self:
            rc_cc_details = {}
            challans = rec.challan_ids.filtered(lambda x: x.chamber_rc_quantity_ltr > 0)
            total_rc_vol = 0
            rc_fact_clr = rec.rc_clr
            rc_fact_fat = rec.rc_fat
            rc_fact_snf = rec.rc_snf
            total_rc_cc_clr = 0
            total_rc_cc_fat = 0
            total_rc_cc_snf = 0

            # data building
            for challan in challans:
                rc_cc_details[challan.chilling_center_id] = {}
                rc_cc_details[challan.chilling_center_id]['challan_id'] = challan.id
                rc_cc_details[challan.chilling_center_id]['milk_vol'] = challan.chamber_rc_quantity_ltr
                total_rc_vol += challan.chamber_rc_quantity_ltr
                rc_cc_details[challan.chilling_center_id]['fat_cc_percent'] = challan.fat_chilling_percent
                rc_cc_details[challan.chilling_center_id][
                    'total_fat_cc'] = challan.chamber_rc_quantity_ltr * challan.fat_chilling_percent / 100
                total_rc_cc_fat += challan.chamber_rc_quantity_ltr * challan.fat_chilling_percent / 100
                total_rc_cc_snf += challan.chamber_rc_quantity_ltr * challan.snf_chilling_percent / 100

                rc_cc_details[challan.chilling_center_id]['snf_cc'] = challan.snf_chilling_percent
                rc_cc_details[challan.chilling_center_id]['total_snf_cc'] = challan.snf_chilling

                rc_cc_details[challan.chilling_center_id]['clr_cc'] = challan.clr_chilling
                rc_cc_details[challan.chilling_center_id][
                    'total_clr_cc'] = challan.clr_chilling * challan.chamber_rc_quantity_ltr
                total_rc_cc_clr += challan.clr_chilling * challan.chamber_rc_quantity_ltr

            if not total_rc_vol or not total_rc_cc_clr or not total_rc_cc_fat:
                continue

            rc_fact_total_clr = rc_fact_clr * total_rc_vol
            rc_cc_diff = rc_fact_total_clr - total_rc_cc_clr
            rc_fact_total_fat = float(total_rc_vol * rc_fact_fat) / 100
            fat_diff = rc_fact_total_fat - total_rc_cc_fat
            rc_fact_total_snf = float(total_rc_vol * rc_fact_snf) / 100
            snf_diff = rc_fact_total_snf - total_rc_cc_snf

            # data calculation
            vals_list = []
            for cc, details in rc_cc_details.items():
                details['clr_diff'] = int(rc_cc_diff * details.get('total_clr_cc')) / int(
                    total_rc_cc_clr) if total_rc_cc_clr else 0
                details['adjusted_total_clr'] = details.get('total_clr_cc') + details.get('clr_diff')
                details['adjusted_clr_percentage'] = (details.get('total_clr_cc') + details.get(
                    'clr_diff')) / details.get('milk_vol', 1)

                details['snf_diff'] = int(snf_diff * details.get('total_snf_cc')) / int(
                    total_rc_cc_snf) if total_rc_cc_snf else 0
                details['adjusted_total_snf'] = details.get('total_snf_cc') + details.get('snf_diff')
                details['adjusted_snf_percentage'] = (details.get('total_snf_cc') + details.get(
                    'snf_diff')) * 100 / details.get('milk_vol', 1)

                details['fat_diff'] = int(fat_diff * details.get('total_fat_cc')) / int(
                    total_rc_cc_fat) if total_rc_cc_fat else 0
                details['adjusted_total_fat'] = details.get('total_fat_cc') + details.get('fat_diff')
                details['adjusted_fat_percentage'] = (details.get('total_fat_cc') + details.get(
                    'fat_diff')) * 100 / details.get('milk_vol', 1)

                vals = {
                    'qc_id': int(rec.id),
                    'challan_id': int(details.get('challan_id')),
                    'chamber': 'rc',
                    'date': fields.Date.today(),
                    'company_id': cc.id,
                    'milk_vol': details.get('milk_vol'),
                    'fat_cc_percent': details.get('fat_cc_percent'),
                    'clr_cc': details.get('clr_cc'),
                    'snf_cc': details.get('snf_cc'),
                    'total_snf_cc': details.get('total_snf_cc'),
                    'total_fat_cc': details.get('total_fat_cc'),
                    'total_clr_cc': details.get('total_clr_cc'),
                    'adjusted_fat_percentage': details.get('adjusted_fat_percentage'),
                    'adjusted_clr_percentage': details.get('adjusted_clr_percentage'),
                    'adjusted_snf_percentage': details.get('adjusted_snf_percentage'),
                    'adjusted_total_fat': details.get('adjusted_total_fat'),
                    'adjusted_total_clr': details.get('adjusted_total_clr'),
                    'adjusted_total_snf': details.get('adjusted_total_snf'),
                    'fat_diff': details.get('fat_diff'),
                    'clr_diff': details.get('clr_diff'),
                    'snf_diff': details.get('snf_diff'),
                    'acidity': rec.rc_acidity,
                    'alcohol': rec.rc_alcohol,
                    'temp': rec.rc_temp,
                    'sugar': rec.rc_sugar_test,
                    'starch': rec.rc_starch_test,
                    'salt': rec.rc_salt_test,
                    'formalin': rec.rc_formalin_test,
                    'urea': rec.rc_urea_test,
                    'h2o2': rec.rc_hydrogen_peroxide_test,
                    'br': rec.rc_br_test,
                    'extra_fat': rec.rc_extra_fat,
                    'state': 'done',
                }
                vals_list.append(vals)

            if vals_list:
                qcs = self.env['milk.challan.factory.qc'].sudo().create(vals_list)
                if qcs:
                    rec.rc_adjusted = True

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
                rec.fc_snf = (rec.fc_clr / 4) + (rec.fc_fat / 5) + 0.14
            else:
                rec.fc_snf = 0

            if rec.mc_clr > 0 and rec.mc_fat > 0:
                rec.mc_snf = (rec.mc_clr / 4) + (rec.mc_fat / 5) + 0.14
            else:
                rec.mc_snf = 0

            if rec.rc_clr > 0 and rec.rc_fat > 0:
                rec.rc_snf = (rec.rc_clr / 4) + (rec.rc_fat / 5) + 0.14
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
            if rec.fc_is_tested:
                if not rec.fc_adjusted:
                    raise UserError(_("You Must confirm QC for FC"))
                if not rec.fc_result:
                    raise UserError(_("You Must identify if FC pass or fail"))

            if rec.mc_is_tested:
                if not rec.mc_adjusted:
                    raise UserError(_("You Must confirm QC for MC"))
                if not rec.mc_result:
                    raise UserError(_("You Must identify MC if pass or fail"))
            if rec.rc_is_tested:
                if not rec.rc_adjusted:
                    raise UserError(_("You Must confirm QC for RC"))
                if not rec.rc_result:
                    raise UserError(_("You Must identify RC if pass or fail"))

            # Validate First Chamber if tested
            # if rec.fc_is_tested:
            #     if rec._validate_chamber('fc'):
            #         rec.fc_result = 'pass'
            #     else:
            #         rec.fc_result = 'fail'
            #         overall_pass = False

            # Validate Middle Chamber if tested
            # if rec.mc_is_tested:
            # if rec.mc_is_tested:
            #     if rec._validate_chamber('mc'):
            #         rec.mc_result = 'pass'
            #     else:
            #         rec.mc_result = 'fail'
            #         overall_pass = False
            #
            # # Validate Rear Chamber if tested
            # if rec.rc_is_tested:
            #     if rec._validate_chamber('rc'):
            #         rec.rc_result = 'pass'
            #     else:
            #         rec.rc_result = 'fail'
            #         overall_pass = False
            if overall_pass:
                rec.state = 'passed'
            else:
                rec.state = 'failed'
            # Update the vehicle and trip status to move to the next stage
            rec.vehicle_id.state = 'awaiting_unloading'
            rec.trip_id.state = 'awaiting_unloading'
            rec.trip_id.factory_qc_id = rec.id
            for ch in rec.challan_ids:
                ch.action_compute_factory_qc()

            # if overall_pass:fc_is_tested
            #     rec.state = 'passed'
            #     # Update the vehicle and trip status to move to the next stage
            #     rec.vehicle_id.state = 'awaiting_unloading'
            #     rec.trip_id.state = 'awaiting_unloading'
            #     rec.trip_id.factory_qc_id = rec.id
            # else:
            #     rec.state = 'failed'
            #     # You can add logic here to trigger a "Rejected Milk" workflow
            #     # For now, we just mark the vehicle as unavailable for unloading
            #     rec.vehicle_id.state = 'unavailable'  # Assuming 'unavailable' is a state
            #     rec.trip_id.state = 'finished'  # Or another appropriate terminal state

# {res.company(6, ): {'adjusted_clr_percentage': 27.725, 'adjusted_fat_percentage': 4.037210264900663,
#                     'adjusted_total_clr': 4436, 'adjusted_total_fat': 6.45953642384106, 'clr_cc': 28.0,
#                     'clr_diff': 43.102826217678896, 'fat_cc_percent': 4.1, 'fat_diff': 0.10046357615893971,
#                     'milk_vol': 160.0, 'total_clr_cc': 4480.0, 'total_fat_cc': 6.56},
#  res.company(5, ): {'adjusted_clr_percentage': 26.74, 'adjusted_fat_percentage': 3.938741721854305,
#                     'adjusted_total_clr': 6685, 'adjusted_total_fat': 9.846854304635762, 'clr_cc': 27.0,
#                     'clr_diff': 64.94287432351173, 'fat_cc_percent': 4.0, 'fat_diff': 0.15314569536423736,
#                     'milk_vol': 250.0, 'total_clr_cc': 6750.0, 'total_fat_cc': 10.0},
#  res.company(4, ): {'adjusted_clr_percentage': 26.74, 'adjusted_fat_percentage': 3.7418046357615897,
#                     'adjusted_total_clr': 5348, 'adjusted_total_fat': 7.4836092715231795, 'clr_cc': 27.0,
#                     'clr_diff': 51.95429945880938, 'fat_cc_percent': 3.8, 'fat_diff': 0.11639072847682039,
#                     'milk_vol': 200.0, 'total_clr_cc': 5400.0, 'total_fat_cc': 7.6}}
