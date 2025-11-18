# -*- coding: utf-8 -*-

from odoo import models, fields, api
from odoo.exceptions import UserError


class MilkDeliveryQCWizard(models.TransientModel):
    _name = 'milk.delivery.qc.wizard'
    _description = 'Milk Delivery Quality Check Wizard'

    milk_transfer_id = fields.Many2one('milk.transfer', string='Milk Transfer', required=True, ondelete='cascade')
    
    # Chamber fully loaded status from milk transfer
    chamber_fc_is_fully_loaded = fields.Boolean(
        string='FC Chamber Fully Loaded',
        related='milk_transfer_id.chamber_fc_is_fully_loaded',
        readonly=True
    )
    chamber_mc_is_fully_loaded = fields.Boolean(
        string='MC Chamber Fully Loaded',
        related='milk_transfer_id.chamber_mc_is_fully_loaded',
        readonly=True
    )
    chamber_rc_is_fully_loaded = fields.Boolean(
        string='RC Chamber Fully Loaded',
        related='milk_transfer_id.chamber_rc_is_fully_loaded',
        readonly=True
    )
    chamber_fc_is_empty = fields.Boolean(
        string='FC Chamber Empty',
        related='milk_transfer_id.chamber_fc_is_empty',
        readonly=True
    )
    chamber_mc_is_empty = fields.Boolean(
        string='MC Chamber Empty',
        related='milk_transfer_id.chamber_mc_is_empty', 
        readonly=True
    )
    chamber_rc_is_empty = fields.Boolean(
        string='RC Chamber Empty',
        related='milk_transfer_id.chamber_rc_is_empty',
        readonly=True
    )

    # Chemical Consumption Configuration
    qc_chemical_consumption_id = fields.Many2one(
        'qc.chemical.consumption',
        string='QC Chemical Consumption Configuration',
        compute='_compute_qc_chemical_consumption',
        store=True,
        readonly=True,
        help="Chemical consumption configuration from company settings"
    )
    chemical_consumption_line_ids = fields.One2many(
        related='qc_chemical_consumption_id.consumption_line_ids',
        string='Chemical Consumption Details',
        readonly=False
    )

    own_chemical_consumption_line_ids = fields.One2many(
        related='qc_chemical_consumption_id.own_milk_consumption_line_ids',
        string='Chemical Consumption Details',
        readonly=False
    )
    
    # Chamber Selection
    check_fc = fields.Boolean(string='Check FC Chamber')
    check_mc = fields.Boolean(string='Check MC Chamber')
    check_rc = fields.Boolean(string='Check RC Chamber')

    # Chamber-wise Chemical Consumption
    fc_chemical_consumption = fields.Boolean(
        string='FC Chemical Consumption',
        default=False,
        help="Enable to track chemical consumption for FC chamber"
    )
    mc_chemical_consumption = fields.Boolean(
        string='MC Chemical Consumption',
        default=False,
        help="Enable to track chemical consumption for MC chamber"
    )
    rc_chemical_consumption = fields.Boolean(
        string='RC Chemical Consumption',
        default=False,
        help="Enable to track chemical consumption for RC chamber"
    )

    own_chemical_consumption = fields.Boolean(
        string='Own Chemical Consumption',
        default=False,
        help="Enable to track chemical consumption for own chamber"
    )
    
    # FC Chamber QC Fields
    fc_chamber_clean = fields.Selection([
        ('ok', 'OK'),
        ('not_ok', 'Not OK')
    ], string='FC Chamber Clean', default='ok')
    fc_custick = fields.Selection([
        ('positive', '(+) Positive'),
        ('negative', '(-) Negative')
    ], string='FC Custick', default='negative')
    
    # FC Organoleptic
    fc_smell = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='FC Smell', default='pass')
    fc_taste = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='FC Taste', default='pass')
    fc_color = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='FC Color', default='pass')
    
    # FC Adulteration Test
    fc_soda = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Soda', default='negative')
    fc_formalin = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Formalin', default='negative')
    fc_salt = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Salt', default='negative')
    fc_sugar = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Sugar', default='negative')
    fc_hydrogen_peroxide = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Hydrogen Peroxide', default='negative')
    fc_vegetable_fat = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Vegetable Fat', default='negative')
    fc_starch = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Starch', default='negative')
    fc_urea = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Urea', default='negative')
    
    # FC Chemical & Physical Tests
    fc_fat = fields.Float(string='FC Fat (%)', digits=(5, 2))
    fc_clr = fields.Float(string='FC CLR (Physical)', digits=(5, 2))
    fc_snf = fields.Float(
        string='FC SNF (%, by mass)',
        digits=(5, 2),
        compute='_compute_fc_snf',
        store=True,
    )

    @api.depends('fc_fat', 'fc_clr')
    def _compute_fc_snf(self):
        for rec in self:
            fat = rec.fc_fat or 0.0
            clr = rec.fc_clr or 0.0
            rec.fc_snf = (fat / 5.0) + (clr / 4.0) + 0.14
    fc_acidity = fields.Float(string='FC Acidity', digits=(5, 2))
    fc_alcohol = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='FC Alcohol', default='pass')
    fc_cob = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='FC COB (Clot on Boiling)', default='pass')
    fc_ph = fields.Float(string='FC pH', digits=(5, 2))
    
    @api.depends('milk_transfer_id', 'milk_transfer_id.chilling_center_id')
    def _compute_qc_chemical_consumption(self):
        """Get active QC chemical consumption from company settings"""
        for wizard in self:
            if wizard.milk_transfer_id and wizard.milk_transfer_id.chilling_center_id:
                wizard.qc_chemical_consumption_id = wizard.milk_transfer_id.chilling_center_id.active_qc_chemical_consumption_id
            else:
                wizard.qc_chemical_consumption_id = False
    
    # MC Chamber QC Fields
    mc_chamber_clean = fields.Selection([
        ('ok', 'OK'),
        ('not_ok', 'Not OK')
    ], string='MC Chamber Clean', default='ok')
    mc_custick = fields.Selection([
        ('positive', '(+) Positive'),
        ('negative', '(-) Negative')
    ], string='MC Custick', default='negative')
    
    # MC Organoleptic
    mc_smell = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='MC Smell', default='pass')
    mc_taste = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='MC Taste', default='pass')
    mc_color = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='MC Color', default='pass')
    
    # MC Adulteration Test
    mc_soda = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Soda', default='negative')
    mc_formalin = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Formalin', default='negative')
    mc_salt = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Salt', default='negative')
    mc_sugar = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Sugar', default='negative')
    mc_hydrogen_peroxide = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Hydrogen Peroxide', default='negative')
    mc_vegetable_fat = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Vegetable Fat', default='negative')
    mc_starch = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Starch', default='negative')
    mc_urea = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Urea', default='negative')
    
    # MC Chemical & Physical Tests
    mc_fat = fields.Float(string='MC Fat (%)', digits=(5, 2))
    mc_clr = fields.Float(string='MC CLR (Physical)', digits=(5, 2))
    mc_snf = fields.Float(
        string='MC SNF (%, by mass)',
        digits=(5, 2),
        compute='_compute_mc_snf',
        store=True,
    )

    @api.depends('mc_fat', 'mc_clr')
    def _compute_mc_snf(self):
        for rec in self:
            fat = rec.mc_fat or 0.0
            clr = rec.mc_clr or 0.0
            rec.mc_snf = (fat / 5.0) + (clr / 4.0) + 0.14
    mc_acidity = fields.Float(string='MC Acidity', digits=(5, 2))
    mc_alcohol = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='MC Alcohol', default='pass')
    mc_cob = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='MC COB (Clot on Boiling)', default='pass')
    mc_ph = fields.Float(string='MC pH', digits=(5, 2))
    
    # RC Chamber QC Fields
    rc_chamber_clean = fields.Selection([
        ('ok', 'OK'),
        ('not_ok', 'Not OK')
    ], string='RC Chamber Clean', default='ok')
    rc_custick = fields.Selection([
        ('positive', '(+) Positive'),
        ('negative', '(-) Negative')
    ], string='RC Custick', default='negative')
    
    # RC Organoleptic
    rc_smell = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='RC Smell', default='pass')
    rc_taste = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='RC Taste', default='pass')
    rc_color = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='RC Color', default='pass')
    
    # RC Adulteration Test
    rc_soda = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Soda', default='negative')
    rc_formalin = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Formalin', default='negative')
    rc_salt = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Salt', default='negative')
    rc_sugar = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Sugar', default='negative')
    rc_hydrogen_peroxide = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Hydrogen Peroxide', default='negative')
    rc_vegetable_fat = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Vegetable Fat', default='negative')
    rc_starch = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Starch', default='negative')
    rc_urea = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Urea', default='negative')
    
    # RC Chemical & Physical Tests
    rc_fat = fields.Float(string='RC Fat (%)', digits=(5, 2))
    rc_clr = fields.Float(string='RC CLR (Physical)', digits=(5, 2))
    rc_snf = fields.Float(
        string='RC SNF (%, by mass)',
        digits=(5, 2),
        compute='_compute_rc_snf',
        store=True,
    )

    @api.depends('rc_fat', 'rc_clr')
    def _compute_rc_snf(self):
        for rec in self:
            fat = rec.rc_fat or 0.0
            clr = rec.rc_clr or 0.0
            rec.rc_snf = (fat / 5.0) + (clr / 4.0) + 0.14
    rc_acidity = fields.Float(string='RC Acidity', digits=(5, 2))
    rc_alcohol = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='RC Alcohol', default='pass')
    rc_cob = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='RC COB (Clot on Boiling)', default='pass')
    rc_ph = fields.Float(string='RC pH', digits=(5, 2))
    
    @api.onchange('check_fc')
    def _onchange_check_fc(self):
        """Auto-enable chemical consumption when FC chamber is checked and not empty"""
        if self.check_fc:
            # Only enable chemical consumption if chamber is not empty
            # Force read the related field value
            chamber_empty = self.milk_transfer_id.chamber_fc_is_empty if self.milk_transfer_id else False
            self.fc_chemical_consumption = not chamber_empty
        else:
            self.fc_chemical_consumption = False

    @api.onchange('check_mc')
    def _onchange_check_mc(self):
        """Auto-enable chemical consumption when MC chamber is checked and not empty"""
        if self.check_mc:
            # Only enable chemical consumption if chamber is not empty
            # Force read the related field value
            chamber_empty = self.milk_transfer_id.chamber_mc_is_empty if self.milk_transfer_id else False
            self.mc_chemical_consumption = not chamber_empty
        else:
            self.mc_chemical_consumption = False

    @api.onchange('check_rc')
    def _onchange_check_rc(self):
        """Auto-enable chemical consumption when RC chamber is checked and not empty"""
        if self.check_rc:
            # Only enable chemical consumption if chamber is not empty
            # Force read the related field value
            chamber_empty = self.milk_transfer_id.chamber_rc_is_empty if self.milk_transfer_id else False
            self.rc_chemical_consumption = not chamber_empty
        else:
            self.rc_chemical_consumption = False

    # @api.onchange('check_fc', 'check_mc', 'check_rc')
    # def _onchange_chamber_check(self):
    #     """Validate at least one chamber is selected"""
    #     if not any([self.check_fc, self.check_mc, self.check_rc]):
    #         return {
    #             'warning': {
    #                 'title': 'Warning',
    #                 'message': 'Please select at least one chamber for quality check.'
    #             }
    #         }
    
    def action_save_qc(self):
        """Save QC data and create QC record"""
        self.ensure_one()
        
        if not any([self.check_fc, self.check_mc, self.check_rc]):
            raise UserError('Please select at least one chamber for quality check.')

        # Helper function to prepare chemical consumption data
        def prepare_chemical_consumption_data():
            """Prepare chemical consumption data from configuration"""
            chemical_data = []
            if self.qc_chemical_consumption_id:
                for line in self.qc_chemical_consumption_id.consumption_line_ids:
                    chemical_data.append((0, 0, {
                        'test_name': line.name,
                        'product_id': line.product_id.id,
                        'quantity': line.quantity,
                        'uom_id': line.uom_id.id,
                    }))
            return chemical_data

        # Create QC records for each selected chamber
        qc_records = []
        
        if self.check_fc:
            # Prepare FC chemical consumption data
            fc_chemical_data = prepare_chemical_consumption_data() if self.fc_chemical_consumption else []
            
            # Check if FC chamber is empty
            fc_is_empty = self.milk_transfer_id.chamber_fc_is_empty if self.milk_transfer_id else False

            # Base QC data (Section A - always filled)
            fc_qc_vals = {
                'milk_transfer_id': self.milk_transfer_id.id,
                'chamber_type': 'fc',
                'is_chamber_empty': fc_is_empty,
                'chamber_clean': self.fc_chamber_clean,
                'custick': self.fc_custick,
                'chemical_consumption': self.fc_chemical_consumption,
                'qc_chemical_consumption_id': self.qc_chemical_consumption_id.id if self.fc_chemical_consumption else False,
                'chemical_consumption_line_ids': fc_chemical_data,
            }

            # Only add sections B, C, D if chamber is NOT empty
            if not fc_is_empty:
                fc_qc_vals.update({
                    'smell': self.fc_smell,
                    'taste': self.fc_taste,
                    'color': self.fc_color,
                    'soda': self.fc_soda,
                    'formalin': self.fc_formalin,
                    'salt': self.fc_salt,
                    'sugar': self.fc_sugar,
                    'hydrogen_peroxide': self.fc_hydrogen_peroxide,
                    'vegetable_fat': self.fc_vegetable_fat,
                    'starch': self.fc_starch,
                    'urea': self.fc_urea,
                    'fat': self.fc_fat,
                    'clr': self.fc_clr,
                    'snf': self.fc_snf,
                    'acidity': self.fc_acidity,
                    'alcohol': self.fc_alcohol,
                    'cob': self.fc_cob,
                    'ph': self.fc_ph,
                })
            else:
                # Chamber is empty - explicitly set all test fields to False/0.0
                fc_qc_vals.update({
                    'smell': False,
                    'taste': False,
                    'color': False,
                    'soda': False,
                    'formalin': False,
                    'salt': False,
                    'sugar': False,
                    'hydrogen_peroxide': False,
                    'vegetable_fat': False,
                    'starch': False,
                    'urea': False,
                    'fat': 0.0,
                    'clr': 0.0,
                    'snf': 0.0,
                    'acidity': 0.0,
                    'alcohol': False,
                    'cob': False,
                    'ph': 0.0,
                })

            fc_qc = self.env['milk.delivery.qc'].create(fc_qc_vals)
            qc_records.append(fc_qc.id)
        
        if self.check_mc:
            # Prepare MC chemical consumption data
            mc_chemical_data = prepare_chemical_consumption_data() if self.mc_chemical_consumption else []
            
            # Check if MC chamber is empty
            mc_is_empty = self.milk_transfer_id.chamber_mc_is_empty if self.milk_transfer_id else False

            # Base QC data (Section A - always filled)
            mc_qc_vals = {
                'milk_transfer_id': self.milk_transfer_id.id,
                'chamber_type': 'mc',
                'is_chamber_empty': mc_is_empty,
                'chamber_clean': self.mc_chamber_clean,
                'custick': self.mc_custick,
                'chemical_consumption': self.mc_chemical_consumption,
                'qc_chemical_consumption_id': self.qc_chemical_consumption_id.id if self.mc_chemical_consumption else False,
                'chemical_consumption_line_ids': mc_chemical_data,
            }

            # Only add sections B, C, D if chamber is NOT empty
            if not mc_is_empty:
                mc_qc_vals.update({
                    'smell': self.mc_smell,
                    'taste': self.mc_taste,
                    'color': self.mc_color,
                    'soda': self.mc_soda,
                    'formalin': self.mc_formalin,
                    'salt': self.mc_salt,
                    'sugar': self.mc_sugar,
                    'hydrogen_peroxide': self.mc_hydrogen_peroxide,
                    'vegetable_fat': self.mc_vegetable_fat,
                    'starch': self.mc_starch,
                    'urea': self.mc_urea,
                    'fat': self.mc_fat,
                    'clr': self.mc_clr,
                    'snf': self.mc_snf,
                    'acidity': self.mc_acidity,
                    'alcohol': self.mc_alcohol,
                    'cob': self.mc_cob,
                    'ph': self.mc_ph,
                })
            else:
                # Chamber is empty - explicitly set all test fields to False/0.0
                mc_qc_vals.update({
                    'smell': False,
                    'taste': False,
                    'color': False,
                    'soda': False,
                    'formalin': False,
                    'salt': False,
                    'sugar': False,
                    'hydrogen_peroxide': False,
                    'vegetable_fat': False,
                    'starch': False,
                    'urea': False,
                    'fat': 0.0,
                    'clr': 0.0,
                    'snf': 0.0,
                    'acidity': 0.0,
                    'alcohol': False,
                    'cob': False,
                    'ph': 0.0,
                })

            mc_qc = self.env['milk.delivery.qc'].create(mc_qc_vals)
            qc_records.append(mc_qc.id)
        
        if self.check_rc:
            # Prepare RC chemical consumption data
            rc_chemical_data = prepare_chemical_consumption_data() if self.rc_chemical_consumption else []
            
            # Check if RC chamber is empty
            rc_is_empty = self.milk_transfer_id.chamber_rc_is_empty if self.milk_transfer_id else False

            # Base QC data (Section A - always filled)
            rc_qc_vals = {
                'milk_transfer_id': self.milk_transfer_id.id,
                'chamber_type': 'rc',
                'is_chamber_empty': rc_is_empty,
                'chamber_clean': self.rc_chamber_clean,
                'custick': self.rc_custick,
                'chemical_consumption': self.rc_chemical_consumption,
                'qc_chemical_consumption_id': self.qc_chemical_consumption_id.id if self.rc_chemical_consumption else False,
                'chemical_consumption_line_ids': rc_chemical_data,
            }

            # Only add sections B, C, D if chamber is NOT empty
            if not rc_is_empty:
                rc_qc_vals.update({
                    'smell': self.rc_smell,
                    'taste': self.rc_taste,
                    'color': self.rc_color,
                    'soda': self.rc_soda,
                    'formalin': self.rc_formalin,
                    'salt': self.rc_salt,
                    'sugar': self.rc_sugar,
                    'hydrogen_peroxide': self.rc_hydrogen_peroxide,
                    'vegetable_fat': self.rc_vegetable_fat,
                    'starch': self.rc_starch,
                    'urea': self.rc_urea,
                    'fat': self.rc_fat,
                    'clr': self.rc_clr,
                    'snf': self.rc_snf,
                    'acidity': self.rc_acidity,
                    'alcohol': self.rc_alcohol,
                    'cob': self.rc_cob,
                    'ph': self.rc_ph,
                })
            else:
                # Chamber is empty - explicitly set all test fields to False/0.0
                rc_qc_vals.update({
                    'smell': False,
                    'taste': False,
                    'color': False,
                    'soda': False,
                    'formalin': False,
                    'salt': False,
                    'sugar': False,
                    'hydrogen_peroxide': False,
                    'vegetable_fat': False,
                    'starch': False,
                    'urea': False,
                    'fat': 0.0,
                    'clr': 0.0,
                    'snf': 0.0,
                    'acidity': 0.0,
                    'alcohol': False,
                    'cob': False,
                    'ph': 0.0,
                })

            rc_qc = self.env['milk.delivery.qc'].create(rc_qc_vals)
            qc_records.append(rc_qc.id)
        
        # Create QC record for own milk chemical consumption if enabled
        if self.own_chemical_consumption and self.qc_chemical_consumption_id:
            own_milk_chemical_data = []
            for line in self.qc_chemical_consumption_id.own_milk_consumption_line_ids:
                own_milk_chemical_data.append((0, 0, {
                    'test_name': line.name,
                    'product_id': line.product_id.id,
                    'quantity': line.quantity,
                    'uom_id': line.uom_id.id,
                }))

            if own_milk_chemical_data:
                own_milk_qc = self.env['milk.delivery.qc'].create({
                    'milk_transfer_id': self.milk_transfer_id.id,
                    'chamber_type': 'own_milk',
                    'chemical_consumption': True,
                    'qc_chemical_consumption_id': self.qc_chemical_consumption_id.id,
                    'chemical_consumption_line_ids': own_milk_chemical_data,
                    # Explicitly set all QC fields to False to prevent any defaults
                    'chamber_clean': False,
                    'custick': False,
                    'smell': False,
                    'taste': False,
                    'color': False,
                    'soda': False,
                    'formalin': False,
                    'salt': False,
                    'sugar': False,
                    'hydrogen_peroxide': False,
                    'vegetable_fat': False,
                    'starch': False,
                    'urea': False,
                    'fat': 0.0,
                    'clr': 0.0,
                    'snf': 0.0,
                    'acidity': 0.0,
                    'alcohol': False,
                    'cob': False,
                    'ph': 0.0,
                })
                qc_records.append(own_milk_qc.id)

        return {'type': 'ir.actions.act_window_close'}


class MilkDeliveryQC(models.Model):
    _name = 'milk.delivery.qc'
    _description = 'Milk Delivery Quality Check'
    _order = 'create_date desc'

    name = fields.Char(string='QC Reference', compute='_compute_name', store=True)
    milk_transfer_id = fields.Many2one('milk.transfer', string='Milk Transfer', required=True, ondelete='cascade')
    chamber_type = fields.Selection([
        ('fc', 'FC Chamber'),
        ('mc', 'MC Chamber'),
        ('rc', 'RC Chamber'),
        ('own_milk', 'Own Milk Consumption')
    ], string='Chamber Type', required=True)
    
    is_chamber_empty = fields.Boolean(
        string='Chamber Was Empty',
        default=False,
        help="Indicates if the chamber was empty during QC (only section A was checked)"
    )

    qc_date = fields.Datetime(string='QC Date', default=fields.Datetime.now, required=True)
    qc_by = fields.Many2one('res.users', string='QC By', default=lambda self: self.env.user, required=True)
    
    # Chemical Consumption Fields
    chemical_consumption = fields.Boolean(
        string='Chemical Consumption',
        default=False,
        help="Enable to track chemical consumption for this quality check"
    )
    qc_chemical_consumption_id = fields.Many2one(
        'qc.chemical.consumption',
        string='QC Chemical Consumption Configuration',
        help="Chemical consumption configuration used for this QC"
    )
    chemical_consumption_line_ids = fields.One2many(
        'qc.chemical.consumption.detail',
        'qc_id',
        string='Chemical Consumption Details'
    )
    
    # Stock Picking for Chemical Consumption
    chemical_picking_id = fields.Many2one(
        'stock.picking',
        string='Chemical Consumption Stock Out',
        readonly=True,
        help="Stock picking for chemical consumption"
    )
    chemical_picking_state = fields.Selection(
        related='chemical_picking_id.state',
        string='Chemical Stock Status',
        readonly=True
    )
    
    # A. Chamber Clean & Custick
    chamber_clean = fields.Selection([
        ('ok', 'OK'),
        ('not_ok', 'Not OK')
    ], string='Chamber Clean')
    custick = fields.Selection([
        ('positive', '(+) Positive'),
        ('negative', '(-) Negative')
    ], string='Custick')
    
    # B. Organoleptic
    smell = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='B1. Smell')
    taste = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='B2. Taste')
    color = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='B3. Color')
    
    # C. Adulteration Test
    soda = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='C1. Soda')
    formalin = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='C2. Formalin')
    salt = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='C3. Salt')
    sugar = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='C4. Sugar')
    hydrogen_peroxide = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='C5. Hydrogen Peroxide')
    vegetable_fat = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='C6. Vegetable Fat')
    starch = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='C7. Starch')
    urea = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='C8. Urea')
    
    # D. Chemical & Physical Tests
    fat = fields.Float(string='D1. Fat (%)', digits=(5, 2))
    clr = fields.Float(string='D2. CLR (Physical)', digits=(5, 2))
    snf = fields.Float(string='D3. SNF (%, by mass)', digits=(5, 2))
    acidity = fields.Float(string='D4. Acidity', digits=(5, 2))
    alcohol = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='D5. Alcohol')
    cob = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='D6. COB (Clot on Boiling)')
    ph = fields.Float(string='D7. pH', digits=(5, 2))
    
    @api.depends('milk_transfer_id', 'chamber_type', 'create_date')
    def _compute_name(self):
        for record in self:
            if record.milk_transfer_id and record.chamber_type:
                chamber_name = dict(record._fields['chamber_type'].selection).get(record.chamber_type)
                record.name = f"{record.milk_transfer_id.name} - {chamber_name}"
            else:
                record.name = 'New QC'
    
    @api.model_create_multi
    def create(self, vals_list):
        """Override create to auto-create chemical consumption stock picking"""
        records = super().create(vals_list)
        for record in records:
            if record.chemical_consumption and record.chemical_consumption_line_ids:
                record._create_chemical_stock_picking()
        return records
    
    def _create_chemical_stock_picking(self):
        """Create stock picking for chemical consumption"""
        self.ensure_one()
        
        if self.chemical_picking_id:
            return  # Picking already created
        
        if not self.chemical_consumption or not self.chemical_consumption_line_ids:
            return  # No chemical consumption to process
        
        # Get company from milk transfer
        company = self.milk_transfer_id.chilling_center_id or self.env.company
        
        # Get source location (where chemicals are stored)
        source_location = self.milk_transfer_id.default_location_id
        if not source_location:
            # Fallback to default stock location
            source_location = self.env['stock.location'].search([
                ('usage', '=', 'internal'),
                ('company_id', '=', company.id)
            ], limit=1)
        
        if not source_location:
            raise UserError("No source location found for chemical consumption. Please configure location in company settings.")
        
        # Get destination location (virtual location for consumption)
        dest_location =  company.chemical_consumption_location_id
        # if not dest_location:
        #     # Fallback to creating/finding a virtual consumption location
        #     dest_location = self.env['stock.location'].search([
        #         ('usage', '=', 'production'),
        #         ('company_id', 'in', [company.id, False])
        #     ], limit=1)
        
        if not dest_location:
            raise UserError("No virtual consumption location found. Please check your stock configuration.")
        
        # Get internal picking type
        picking_type = self.env['stock.picking.type'].search([
            ('code', '=', 'internal'),
            ('company_id', '=', company.id)
        ], limit=1)
        
        if not picking_type:
            raise UserError("No internal transfer picking type found for chemical consumption.")
        
        # Create stock picking
        picking_vals = {
            'picking_type_id': picking_type.id,
            'location_id': source_location.id,
            'location_dest_id': dest_location.id,
            'origin': f'QC Chemical Consumption - {self.name}',
            'move_type': 'direct',
            'company_id': company.id,
        }
        
        picking = self.env['stock.picking'].create(picking_vals)
        
        # Create stock moves for each chemical consumed
        for line in self.chemical_consumption_line_ids:
            if line.quantity > 0:
                move_vals = {
                    'name': f'{line.test_name} - {line.product_id.name}',
                    'product_id': line.product_id.id,
                    'product_uom_qty': line.quantity,
                    'product_uom': line.uom_id.id,
                    'picking_id': picking.id,
                    'location_id': source_location.id,
                    'location_dest_id': dest_location.id,
                    'company_id': company.id,
                }
                self.env['stock.move'].create(move_vals)
        
        # Link picking to QC record
        self.chemical_picking_id = picking.id
        
        # Confirm and validate the picking automatically
        picking.action_confirm()
        picking.action_assign()
        
        # Auto-validate if all products are available
        if picking.state == 'assigned':
            picking.button_validate()
    
    def action_view_chemical_picking(self):
        """View chemical consumption stock picking"""
        self.ensure_one()
        
        if not self.chemical_picking_id:
            raise UserError("No chemical consumption stock picking found for this QC record.")
        
        return {
            'type': 'ir.actions.act_window',
            'name': 'Chemical Consumption Stock Out',
            'res_model': 'stock.picking',
            'res_id': self.chemical_picking_id.id,
            'view_mode': 'form',
            'target': 'current',
        }


class QCChemicalConsumptionDetail(models.Model):
    _name = 'qc.chemical.consumption.detail'
    _description = 'QC Chemical Consumption Detail'

    qc_id = fields.Many2one('milk.delivery.qc', string='Quality Check', ondelete='cascade', required=True)
    test_name = fields.Char(string='Test Name', required=True)
    product_id = fields.Many2one('product.product', string='Chemical Product', required=True, domain="[('is_chemical', '=', True)]")
    quantity = fields.Float(string='Quantity Consumed', required=True)
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', required=True)


