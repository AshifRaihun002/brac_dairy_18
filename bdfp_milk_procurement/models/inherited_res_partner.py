from odoo import api, models

class ResPartner(models.Model):
    _inherit = "res.partner"

    @api.model
    def get_user_role_statistics(self):
        """
        Get statistics for farmers, society managers, and model farmers
        Returns active and inactive counts for each role
        using the custom 'active_status' field.
        """

        farmer_active = self.search_count([
            ('is_farmer', '=', True),
            ('active_status', '=', 'active')
        ])
        farmer_inactive = self.search_count([
            ('is_farmer', '=', True),
            ('active_status', '=', 'inactive')
        ])

        # Society Manager statistics
        society_active = self.search_count([
            ('is_society_manager', '=', True),
            ('active_status', '=', 'active')
        ])
        society_inactive = self.search_count([
            ('is_society_manager', '=', True),
            ('active_status', '=', 'inactive')
        ])

        # Model Farmer statistics
        model_active = self.search_count([
            ('is_model_farmer', '=', True),
            ('active_status', '=', 'active')
        ])
        model_inactive = self.search_count([
            ('is_model_farmer', '=', True),
            ('active_status', '=', 'inactive')
        ])

        return {
            'farmer': {
                'active': farmer_active,
                'inactive': farmer_inactive,
                'total': farmer_active + farmer_inactive
            },
            'society_manager': {
                'active': society_active,
                'inactive': society_inactive,
                'total': society_active + society_inactive
            },
            'model_farmer': {
                'active': model_active,
                'inactive': model_inactive,
                'total': model_active + model_inactive
            }
        }
