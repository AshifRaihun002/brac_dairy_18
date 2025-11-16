# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class InheritStockLocation(models.Model):
    _inherit = 'stock.location'

    is_silo = fields.Boolean(string='Is Silo', default=False)
    is_plant = fields.Boolean(string='Is Plant', default=False)

class FactoryPlant(models.Model):
    _name = 'factory.plant'
    _description = 'Factory Plant'
    _order = 'name'
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(string='Factory Name', required=True, tracking=True)
    code = fields.Char(string='Factory Code', required=True, tracking=True)
    location_id = fields.Many2one(
        'stock.location',
        string='Plant Location',
        required=True,
        domain="[('usage', '=', 'internal'),('is_plant', '=', True)]"
    )
    silo_ids = fields.One2many('silo.management', 'plant_id', string='Silos',tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True
    )

    # @api.model_create_multi
    # def create(self, vals_list):
    #     for val in vals_list:
    #         if val.get('name') == 'New':
    #             val['name'] = self.env['ir.sequence'].next_by_code('factory.plant.seq') or '/'
    #     return super(FactoryPlant, self).create(vals_list)

class SiloManagement(models.Model):
    """
    Manages milk silos in the dairy.
    Tracks capacity, available space, and other silo-related information.
    """
    _name = 'silo.management'
    _description = 'Silo Management'
    _order = 'name'
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(string='Silo Name', required=True, tracking=True)
    code = fields.Char(string='Silo Code', required=True, tracking=True)
    plant_id = fields.Many2one('factory.plant', string='Plant', tracking=True)
    capacity_kgs = fields.Float(
        string='Capacity (Kgs)',
        required=True,
        tracking=True,
        help="Maximum capacity of the silo in kilograms"
    )
    available_space_kgs = fields.Float(
        string='Available Space (Kgs)',
        compute='_compute_available_space',
        store=True,
        help="Current available space in the silo in kilograms"
    )
    current_quantity = fields.Float(
        string='Current Quantity (Kgs)',
        default=0.0,
        tracking=True,
        help="Current quantity of milk in the silo in kilograms"
    )
    previous_quantity = fields.Float(
        string='Previous Quantity (Kgs)',
        default=0.0,
        tracking=True,
        store=True,
        compute='_compute_current_silo_qty',
        help="Previous quantity of milk in the silo in kilograms"
    )

    @api.depends('current_quantity')
    def _compute_current_silo_qty(self):
        for rec in self:
            if rec._origin.current_quantity:
                rec.previous_quantity = rec._origin.current_quantity
    location_id = fields.Many2one(
        'stock.location',
        string='Location',
        required=True,
        domain="[('usage', '=', 'internal'),('is_silo', '=', True)]"
    )
    active = fields.Boolean(default=True, tracking=True)
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True
    )
    note = fields.Text(string='Notes')
    state = fields.Selection([
        ('active', 'Active'),
        ('archived', 'Archived'),
    ], string='Status', default='active')

    _sql_constraints = [
        ('name_company_uniq', 'unique (name, company_id)',
         'Silo name must be unique per company!'),
        ('code_company_uniq', 'unique (code, company_id)',
         'Silo code must be unique per company!'),
        ('check_capacity', 'CHECK(capacity_kgs >= 0)',
         'Silo capacity cannot be negative!'),
        ('check_current_quantity', 'CHECK(current_quantity >= 0)',
         'Current quantity cannot be negative!'),
    ]
    quality_ids = fields.One2many(
        'silo.milk.quality',
        'silo_id',
        string="Quality Records"
    )

    current_quality_id = fields.Many2one(
        'silo.milk.quality',
        string="Current Milk Quality",
        compute='_compute_current_quality_id',
        store=True,
        help="The single, active quality record for this silo."
    )

    @api.depends('quality_ids')
    def _compute_current_quality_id(self):
        """
        Finds the single quality record for this silo.
        The SQL constraint on silo.milk.quality ensures there is only one.
        """
        for silo in self:
            silo.current_quality_id = silo.quality_ids[0] if silo.quality_ids else False

    @api.model_create_multi
    def create(self, vals_list):
        """
        Override create to automatically generate a blank quality
        record for each new silo.
        """
        silos = super(SiloManagement, self).create(vals_list)
        quality_model = self.env['silo.milk.quality']
        for silo in silos:
            quality_model.create({'silo_id': silo.id})
        return silos

    def remove_quantity(self, quantity):
        """
        Override remove_quantity to check if the silo is being emptied.
        If it is, reset the quality parameters.
        """
        super(SiloManagement, self).remove_quantity(quantity)
        for silo in self:
            if silo.current_quantity == 0 and silo.current_quality_id:
                silo.current_quality_id.reset_quality()
        return True

    def write(self, vals):
        """
        Override write to prevent current_quantity from being set to 0 manually
        without resetting quality.
        """
        res = super(SiloManagement, self).write(vals)
        if 'current_quantity' in vals and vals['current_quantity'] == 0:
            for silo in self:
                if silo.current_quality_id:
                    silo.current_quality_id.reset_quality()
        return res

    @api.depends('capacity_kgs', 'current_quantity')
    def _compute_available_space(self):
        for silo in self:
            silo.available_space_kgs = max(0, silo.capacity_kgs - silo.current_quantity)

    @api.constrains('current_quantity', 'capacity_kgs')
    def _check_quantity_vs_capacity(self):
        for silo in self:
            if silo.current_quantity > silo.capacity_kgs:
                raise ValidationError(_(
                    "Current quantity (%s kgs) cannot exceed silo capacity (%s kgs)") %
                                      (silo.current_quantity, silo.capacity_kgs))

    def add_quantity(self, quantity):
        """
        Add quantity to the silo.
        :param float quantity: Quantity to add in kgs
        :return: True if successful
        """
        self.ensure_one()
        if quantity < 0:
            raise ValidationError(_("Cannot add negative quantity to silo"))

        if self.available_space_kgs < quantity:
            raise ValidationError(_(
                "Not enough space in silo. Available: %s kgs, Tried to add: %s kgs") %
                                  (self.available_space_kgs, quantity))

        self.current_quantity += quantity
        return True

    def remove_quantity(self, quantity):
        """
        Remove quantity from the silo.
        :param float quantity: Quantity to remove in kgs
        :return: True if successful
        """
        self.ensure_one()
        if quantity < 0:
            raise ValidationError(_("Cannot remove negative quantity from silo"))

        if self.current_quantity < quantity:
            raise ValidationError(_(
                "Not enough quantity in silo. Current: %s kgs, Tried to remove: %s kgs") %
                                  (self.current_quantity, quantity))

        self.current_quantity -= quantity
        return True


class SiloMilkQuality(models.Model):
    """
    Tracks the weighted-average quality of milk inside a specific silo.

    Each silo has one unique SiloMilkQuality record. This record's
    values are updated every time new milk is unloaded into the silo,
    recalculating the average FAT, CLR, Acidity, etc., based on the
    new and existing quantities.
    """
    _name = 'silo.milk.quality'
    _description = 'Silo Milk Quality'
    _rec_name = 'silo_id'

    silo_id = fields.Many2one(
        'silo.management',
        string='Silo',
        required=True,
        ondelete='cascade',
        index=True,
        help="The silo this quality record belongs to."
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        related='silo_id.company_id',
        store=True
    )

    # --- Weighted Average QC Attributes ---
    fat_percent = fields.Float(
        string='Avg. FAT %',
        digits='Product Price',
        help="Weighted average FAT percentage in the silo."
    )
    clr = fields.Float(
        string='Avg. CLR',
        help="Weighted average Corrected Lactometer Reading (CLR) in the silo."
    )
    snf_percent = fields.Float(
        string='Avg. SNF %',
        compute='_compute_snf',
        store=True,
        digits='Product Price',
        help="Weighted average SNF percentage, calculated from Avg. FAT and Avg. CLR."
    )
    acidity_percent = fields.Float(
        string='Avg. Acidity %',
        help="Weighted average Acidity percentage."
    )
    temp = fields.Float(
        string='Avg. Temperature (°C)',
        help="Weighted average temperature of the milk in the silo."
    )
    mbrt = fields.Integer(
        string='Avg. MBRT',
        help="Weighted average Methylene Blue Reduction Time (MBRT)."
    )

    # --- Contamination / Adulteration Status ---
    # If a 'positive' test milk is added, the whole silo is marked 'positive'.
    alcohol_test = fields.Selection(
        [('negative', 'Negative'), ('positive', 'Positive')],
        string="Alcohol Test Status",
        default='negative',
        help="Set to 'Positive' if any milk added has failed this test."
    )
    sugar_test = fields.Selection(
        [('negative', 'Negative'), ('positive', 'Positive')],
        string="Sugar Test Status",
        default='negative',
        help="Set to 'Positive' if any milk added has failed this test."
    )
    salt_test = fields.Selection(
        [('negative', 'Negative'), ('positive', 'Positive')],
        string="Salt Test Status",
        default='negative',
        help="Set to 'Positive' if any milk added has failed this test."
    )

    # --- Tracking ---
    last_updated = fields.Datetime(
        string='Last Updated',
        readonly=True,
        default=fields.Datetime.now
    )
    last_unloading_id = fields.Many2one(
        'milk.qc.check',
        string='Last Unloading QC',
        readonly=True,
        help="The last QC check that was unloaded into this silo."
    )

    _sql_constraints = [
        ('silo_id_uniq', 'unique(silo_id)',
         'A silo can only have one quality record. This error indicates a data integrity problem.')
    ]

    @api.depends('fat_percent', 'clr')
    def _compute_snf(self):
        """
        Calculates Solids-Not-Fat (SNF) based on Fat and CLR.
        Formula: SNF = (CLR / 4) + (FAT * 0.22) + 0.72
        (Using the formula from milk.qc.check)
        """
        for rec in self:
            if rec.clr > 0 or rec.fat_percent > 0:
                safe_clr = max(0.0, rec.clr)
                safe_fat = max(0.0, rec.fat_percent)
                # SNF = (CLR / 4) + (FAT * 0.22) + 0.72
                rec.snf_percent = (safe_clr / 4.0) + (safe_fat /5) + 0.14
            else:
                rec.snf_percent = 0.0

    def update_quality(self, new_qty_kgs, qc_data, unloading_qc_id=None):
        """
        Updates the silo's quality values based on new milk being added.
        This performs a weighted average calculation.
        This method is intended to be called by the unloading process.

        :param float new_qty_kgs: The quantity (in Kgs) of the new milk being added.
        :param dict qc_data: A dictionary with the new milk's QC values.
                              e.g., {'fat': 4.1, 'clr': 28.0, 'acidity': 0.15, ...}
        :param int unloading_qc_id: Optional ID of the milk.qc.check record.
        """
        self.ensure_one()

        # Get current quantity BEFORE adding the new milk
        current_qty_kgs = self.silo_id.current_quantity

        # 1. Add the quantity to the silo.
        # The add_quantity method handles capacity checks.
        self.silo_id.add_quantity(new_qty_kgs)

        # 2. Get the new total quantity
        new_total_qty_kgs = self.silo_id.current_quantity

        if new_total_qty_kgs <= 0:
            # This case should ideally not be hit if new_qty_kgs > 0
            return

        # 3. Calculate new weighted averages
        # Formula: ( (OldQty * OldVal) + (NewQty * NewVal) ) / (OldQty + NewQty)

        vals_to_write = {}

        # --- FAT ---
        current_fat_total = current_qty_kgs * self.fat_percent
        new_fat_total = new_qty_kgs * qc_data.get('fat', 0.0)
        vals_to_write['fat_percent'] = (current_fat_total + new_fat_total) / new_total_qty_kgs

        # --- CLR ---
        current_clr_total = current_qty_kgs * self.clr
        new_clr_total = new_qty_kgs * qc_data.get('clr', 0.0)
        vals_to_write['clr'] = (current_clr_total + new_clr_total) / new_total_qty_kgs

        # --- Acidity ---
        current_acidity_total = current_qty_kgs * self.acidity_percent
        new_acidity_total = new_qty_kgs * qc_data.get('acidity', 0.0)
        vals_to_write['acidity_percent'] = (current_acidity_total + new_acidity_total) / new_total_qty_kgs

        # --- Temperature ---
        current_temp_total = current_qty_kgs * self.temp
        new_temp_total = new_qty_kgs * qc_data.get('temp', 0.0)
        vals_to_write['temp'] = (current_temp_total + new_temp_total) / new_total_qty_kgs

        # --- MBRT ---
        current_mbrt_total = current_qty_kgs * self.mbrt
        new_mbrt_total = new_qty_kgs * qc_data.get('mbrt', 0)
        vals_to_write['mbrt'] = (current_mbrt_total + new_mbrt_total) / new_total_qty_kgs

        # 4. Update contamination status (if 'positive', it stays 'positive')
        if qc_data.get('alcohol') == 'positive':
            vals_to_write['alcohol_test'] = 'positive'
        if qc_data.get('sugar') == 'positive':
            vals_to_write['sugar_test'] = 'positive'
        if qc_data.get('salt') == 'positive':
            vals_to_write['salt_test'] = 'positive'

        # 5. Update tracking fields
        vals_to_write['last_updated'] = fields.Datetime.now()
        if unloading_qc_id:
            vals_to_write['last_unloading_id'] = unloading_qc_id

        self.write(vals_to_write)
        return True

    def reset_quality(self):
        """
        Resets all quality parameters to default (for when the silo is emptied).
        This method assumes the silo quantity has already been set to 0.
        """
        self.ensure_one()
        if self.silo_id.current_quantity > 0:
            raise ValidationError(_(
                "Cannot reset quality parameters while the silo still contains "
                "milk (%s kgs). Please empty the silo first.") %
                                  self.silo_id.current_quantity)

        self.write({
            'fat_percent': 0.0,
            'clr': 0.0,
            'acidity_percent': 0.0,
            'temp': 0.0,
            'mbrt': 0,
            'alcohol_test': 'negative',
            'sugar_test': 'negative',
            'salt_test': 'negative',
            'last_updated': fields.Datetime.now(),
            'last_unloading_id': False
        })
        return True
