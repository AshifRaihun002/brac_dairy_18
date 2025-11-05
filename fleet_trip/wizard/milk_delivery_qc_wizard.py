# -*- coding: utf-8 -*-

from odoo import models, fields, api
from odoo.exceptions import UserError


class MilkDeliveryQCWizard(models.TransientModel):
    _name = 'milk.delivery.qc.wizard'
    _description = 'Milk Delivery Quality Check Wizard'

    milk_transfer_id = fields.Many2one('milk.transfer', string='Milk Transfer', required=True, ondelete='cascade')
    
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
        readonly=True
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
    
    # FC Chamber QC Fields
    fc_chamber_clean = fields.Selection([
        ('ok', 'OK'),
        ('not_ok', 'Not OK')
    ], string='FC Chamber Clean')
    fc_custick = fields.Selection([
        ('positive', '(+) Positive'),
        ('negative', '(-) Negative')
    ], string='FC Custick')
    
    # FC Organoleptic
    fc_smell = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='FC Smell')
    fc_taste = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='FC Taste')
    fc_color = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='FC Color')
    
    # FC Adulteration Test
    fc_soda = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Soda')
    fc_formalin = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Formalin')
    fc_salt = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Salt')
    fc_sugar = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Sugar')
    fc_hydrogen_peroxide = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Hydrogen Peroxide')
    fc_vegetable_fat = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Vegetable Fat')
    fc_starch = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Starch')
    fc_urea = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='FC Urea')
    
    # FC Chemical & Physical Tests
    fc_fat = fields.Float(string='FC Fat (%)', digits=(5, 2))
    fc_clr = fields.Float(string='FC CLR (Physical)', digits=(5, 2))
    fc_snf = fields.Float(string='FC SNF (%, by mass)', digits=(5, 2))
    fc_acidity = fields.Float(string='FC Acidity', digits=(5, 2))
    fc_alcohol = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='FC Alcohol')
    fc_cob = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='FC COB (Clot on Boiling)')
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
    ], string='MC Chamber Clean')
    mc_custick = fields.Selection([
        ('positive', '(+) Positive'),
        ('negative', '(-) Negative')
    ], string='MC Custick')
    
    # MC Organoleptic
    mc_smell = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='MC Smell')
    mc_taste = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='MC Taste')
    mc_color = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='MC Color')
    
    # MC Adulteration Test
    mc_soda = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Soda')
    mc_formalin = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Formalin')
    mc_salt = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Salt')
    mc_sugar = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Sugar')
    mc_hydrogen_peroxide = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Hydrogen Peroxide')
    mc_vegetable_fat = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Vegetable Fat')
    mc_starch = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Starch')
    mc_urea = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='MC Urea')
    
    # MC Chemical & Physical Tests
    mc_fat = fields.Float(string='MC Fat (%)', digits=(5, 2))
    mc_clr = fields.Float(string='MC CLR (Physical)', digits=(5, 2))
    mc_snf = fields.Float(string='MC SNF (%, by mass)', digits=(5, 2))
    mc_acidity = fields.Float(string='MC Acidity', digits=(5, 2))
    mc_alcohol = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='MC Alcohol')
    mc_cob = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='MC COB (Clot on Boiling)')
    mc_ph = fields.Float(string='MC pH', digits=(5, 2))
    
    # RC Chamber QC Fields
    rc_chamber_clean = fields.Selection([
        ('ok', 'OK'),
        ('not_ok', 'Not OK')
    ], string='RC Chamber Clean')
    rc_custick = fields.Selection([
        ('positive', '(+) Positive'),
        ('negative', '(-) Negative')
    ], string='RC Custick')
    
    # RC Organoleptic
    rc_smell = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='RC Smell')
    rc_taste = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='RC Taste')
    rc_color = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='RC Color')
    
    # RC Adulteration Test
    rc_soda = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Soda')
    rc_formalin = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Formalin')
    rc_salt = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Salt')
    rc_sugar = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Sugar')
    rc_hydrogen_peroxide = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Hydrogen Peroxide')
    rc_vegetable_fat = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Vegetable Fat')
    rc_starch = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Starch')
    rc_urea = fields.Selection([
        ('positive', 'Positive'),
        ('negative', 'Negative')
    ], string='RC Urea')
    
    # RC Chemical & Physical Tests
    rc_fat = fields.Float(string='RC Fat (%)', digits=(5, 2))
    rc_clr = fields.Float(string='RC CLR (Physical)', digits=(5, 2))
    rc_snf = fields.Float(string='RC SNF (%, by mass)', digits=(5, 2))
    rc_acidity = fields.Float(string='RC Acidity', digits=(5, 2))
    rc_alcohol = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='RC Alcohol')
    rc_cob = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='RC COB (Clot on Boiling)')
    rc_ph = fields.Float(string='RC pH', digits=(5, 2))
    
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
            
            fc_qc = self.env['milk.delivery.qc'].create({
                'milk_transfer_id': self.milk_transfer_id.id,
                'chamber_type': 'fc',
                'chamber_clean': self.fc_chamber_clean,
                'custick': self.fc_custick,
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
                'chemical_consumption': self.fc_chemical_consumption,
                'qc_chemical_consumption_id': self.qc_chemical_consumption_id.id if self.fc_chemical_consumption else False,
                'chemical_consumption_line_ids': fc_chemical_data,
            })
            qc_records.append(fc_qc.id)
        
        if self.check_mc:
            # Prepare MC chemical consumption data
            mc_chemical_data = prepare_chemical_consumption_data() if self.mc_chemical_consumption else []
            
            mc_qc = self.env['milk.delivery.qc'].create({
                'milk_transfer_id': self.milk_transfer_id.id,
                'chamber_type': 'mc',
                'chamber_clean': self.mc_chamber_clean,
                'custick': self.mc_custick,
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
                'chemical_consumption': self.mc_chemical_consumption,
                'qc_chemical_consumption_id': self.qc_chemical_consumption_id.id if self.mc_chemical_consumption else False,
                'chemical_consumption_line_ids': mc_chemical_data,
            })
            qc_records.append(mc_qc.id)
        
        if self.check_rc:
            # Prepare RC chemical consumption data
            rc_chemical_data = prepare_chemical_consumption_data() if self.rc_chemical_consumption else []
            
            rc_qc = self.env['milk.delivery.qc'].create({
                'milk_transfer_id': self.milk_transfer_id.id,
                'chamber_type': 'rc',
                'chamber_clean': self.rc_chamber_clean,
                'custick': self.rc_custick,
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
                'chemical_consumption': self.rc_chemical_consumption,
                'qc_chemical_consumption_id': self.qc_chemical_consumption_id.id if self.rc_chemical_consumption else False,
                'chemical_consumption_line_ids': rc_chemical_data,
            })
            qc_records.append(rc_qc.id)
        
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
        ('rc', 'RC Chamber')
    ], string='Chamber Type', required=True)
    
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


class QCChemicalConsumptionDetail(models.Model):
    _name = 'qc.chemical.consumption.detail'
    _description = 'QC Chemical Consumption Detail'

    qc_id = fields.Many2one('milk.delivery.qc', string='Quality Check', ondelete='cascade', required=True)
    test_name = fields.Char(string='Test Name', required=True)
    product_id = fields.Many2one('product.product', string='Chemical Product', required=True, domain="[('is_chemical', '=', True)]")
    quantity = fields.Float(string='Quantity Consumed', required=True)
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', required=True)


