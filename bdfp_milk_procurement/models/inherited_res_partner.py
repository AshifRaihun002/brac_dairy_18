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

    @api.model
    def open_users_by_role_and_status(self, role_type, status_type):
        """
        Open a list view of partners filtered by role and status

        :param role_type: 'farmer', 'society_manager', or 'model_farmer'
        :param status_type: 'active', 'inactive', or 'total'
        :return: action dictionary to open partner list view
        """
        # Define domain based on role and status
        domain = []
        view_name = ''

        # Set role filter
        if role_type == 'farmer':
            domain.append(('is_farmer', '=', True))
            role_label = 'Farmers'
        elif role_type == 'society_manager':
            domain.append(('is_society_manager', '=', True))
            role_label = 'Society Managers'
        elif role_type == 'model_farmer':
            domain.append(('is_model_farmer', '=', True))
            role_label = 'Model Farmers'
        else:
            role_label = 'Users'

        # Set status filter
        if status_type == 'active':
            domain.append(('active_status', '=', 'active'))
            status_label = 'Active'
        elif status_type == 'inactive':
            domain.append(('active_status', '=', 'inactive'))
            status_label = 'Inactive'
        else:  # total
            status_label = 'All'

        # Build view name
        view_name = f'{status_label} {role_label}'

        # Use the standard partner action as base
        try:
            action = self.env.ref('base.action_partner_form').read()[0]
        except:
            # Fallback if the reference doesn't exist
            action = {
                'type': 'ir.actions.act_window',
                'res_model': 'res.partner',
                'view_mode': 'tree,form',
            }

        # Override with our custom values
        action.update({
            'name': view_name,
            'domain': domain,
            'context': {'create': False},
            'target': 'current',
        })

        return action