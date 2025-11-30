# -*- coding: utf-8 -*-

from odoo import models, fields, api
from odoo.exceptions import ValidationError


class QualityCheckInherit(models.Model):
    _inherit = 'quality.check'

    # Plant (Many2one)
    plant_id = fields.Many2one(
        'production.plant',
        string='Plant',
        required=True,
        help="Plant name where product is manufactured"
    )

    # Test Date/Time
    test_datetime = fields.Datetime(
        string='Test Date/Time',
        required=True,
        default=fields.Datetime.now,
        help="Timestamp of when the test result was recorded"
    )

    # Quality Test Fields
    fat_percentage = fields.Float(
        string='FAT %',
        digits=(16, 4),
        required=True,
        help="Fat percentage - 4 decimal places precision"
    )

    snf_percentage = fields.Float(
        string='SNF %',
        digits=(16, 4),
        required=True,
        help="SNF percentage - 4 decimal places precision"
    )

    acidity = fields.Float(
        string='Acidity',
        digits=(16, 4),
        help="Acidity measurement - 4 decimal places precision"
    )

    protein = fields.Float(
        string='Protein %',
        digits=(16, 4),
        help="Protein percentage - 4 decimal places precision"
    )

    # # Constraints for validation
    # @api.constrains('fat_percentage', 'snf_percentage', 'acidity', 'protein')
    # def _check_quality_values(self):
    #     for record in self:
    #         if record.fat_percentage < 0 or record.fat_percentage > 100:
    #             raise ValidationError(_("FAT percentage must be between 0 and 100"))
    #         if record.snf_percentage < 0 or record.snf_percentage > 100:
    #             raise ValidationError(_("SNF percentage must be between 0 and 100"))
    #         if record.protein < 0 or record.protein > 100:
    #             raise ValidationError(_("Protein percentage must be between 0 and 100"))
    #         if record.acidity < 0:
    #             raise ValidationError(_("Acidity cannot be negative"))

    # Auto-set manufacturing order based on context when created from MO
    @api.model
    def create(self, vals):
        # If created from manufacturing order context, auto-set the MO
        if self._context.get('active_model') == 'mrp.production' and self._context.get('active_id'):
            vals['manufacturing_order_id'] = self._context.get('active_id')
        return super(QualityCheckInherit, self).create(vals)




class QualityCheckWizardInherit(models.TransientModel):
    _inherit = 'quality.check.wizard'

    # Plant (Many2one)
    plant_id = fields.Many2one(
        'production.plant',
        string='Plant',
        help="Plant name where product is manufactured"
    )

    # Test Date/Time
    test_datetime = fields.Datetime(
        string='Test Date/Time',
        required=True,
        default=fields.Datetime.now,
        help="Timestamp of when the test result was recorded"
    )

    # Quality Test Fields
    fat_percentage = fields.Float(
        string='FAT %',
        digits=(16, 4),
        required=True,
        help="Fat percentage - 4 decimal places precision"
    )

    snf_percentage = fields.Float(
        string='SNF %',
        digits=(16, 4),
        required=True,
        help="SNF percentage - 4 decimal places precision"
    )

    acidity = fields.Float(
        string='Acidity',
        digits=(16, 4),
        help="Acidity measurement - 4 decimal places precision"
    )

    protein = fields.Float(
        string='Protein %',
        digits=(16, 4),
        help="Protein percentage - 4 decimal places precision"
    )

    def _update_current_check_with_custom_fields(self):
        """Update the current quality check with custom field values"""
        if self.current_check_id:
            # Update the quality check record with custom fields
            self.current_check_id.write({
                'plant_id': self.plant_id.id,
                'test_datetime': self.test_datetime,
                'fat_percentage': self.fat_percentage,
                'snf_percentage': self.snf_percentage,
                'acidity': self.acidity,
                'protein': self.protein,
            })

    def do_pass(self):
        # Update custom fields before passing
        self._update_current_check_with_custom_fields()
        # Call parent method
        return super(QualityCheckWizardInherit, self).do_pass()

    def do_fail(self):
        # Update custom fields before failing
        self._update_current_check_with_custom_fields()
        # Call parent method
        return super(QualityCheckWizardInherit, self).do_fail()

    def confirm_measure(self):
        # Update custom fields before confirming measure
        self._update_current_check_with_custom_fields()
        # Call parent method
        return super(QualityCheckWizardInherit, self).confirm_measure()

    def confirm_fail(self):
        # Update custom fields before confirming fail
        self._update_current_check_with_custom_fields()
        # Call parent method
        return super(QualityCheckWizardInherit, self).confirm_fail()

    def do_measure(self):
        # Update custom fields before measuring
        self._update_current_check_with_custom_fields()
        # Call parent method
        return super(QualityCheckWizardInherit, self).do_measure()

    def action_generate_next_window(self):
        # Update custom fields before generating next window
        self._update_current_check_with_custom_fields()
        # Call parent method
        return super(QualityCheckWizardInherit, self).action_generate_next_window()

    @api.onchange('current_check_id')
    def _onchange_current_check_id(self):
        """Update wizard fields when current_check_id changes"""
        if self.current_check_id:
            # Load custom field values from the current quality check
            self.plant_id = self.current_check_id.plant_id
            self.test_datetime = self.current_check_id.test_datetime
            self.fat_percentage = self.current_check_id.fat_percentage
            self.snf_percentage = self.current_check_id.snf_percentage
            self.acidity = self.current_check_id.acidity
            self.protein = self.current_check_id.protein
