from odoo import api, models, fields, _
from odoo.exceptions import UserError


class ResPartner(models.Model):
    _inherit = "res.partner"

    is_farmer = fields.Boolean(string="Is Farmer", default=False)
    is_society_manager = fields.Boolean(string="Is Society Manager", default=False)
    is_model_farmer = fields.Boolean(string="Is Model Farmer", default=False)
    active_status = fields.Selection([
        ('active', 'Active'),
        ('inactive', 'Inactive')
    ], string="Active Status", tracking=True)
    area_id = fields.Many2one('area.area', string="Area", tracking=True)
    region_id = fields.Many2one('region.region', related='area_id.region_id', store=True, string="Region", tracking=True)
    father_husband_name = fields.Char(string="Father / Husband Name", tracking=True)
    village = fields.Char(string="Village")
    post_office = fields.Char(string="Post Office")
    upazila_id = fields.Many2one('misl.upazila', string="Upazila", tracking=True)
    district_id = fields.Many2one('misl.district', string="District", tracking=True, related='upazila_id.district_id',
                                  store=True, readonly=False)
    division_id = fields.Many2one('misl.division', string="Division", tracking=True, related='district_id.division_id',
                                  store=True, readonly=False)
    nationality = fields.Selection([
        ('bangladeshi', 'Bangladeshi'),
        ('others', 'Others')], string="Nationality", tracking=True)
    gender = fields.Selection([
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other')], string="Gender", tracking=True)
    marital_status = fields.Selection([
        ('married', 'Married'),
        ('single', 'Single'),
        ('widowed', 'Widowed'),
    ], string="Marital Status", tracking=True)
    nid_number = fields.Char(string="NID Number", tracking=True)
    mobile_number = fields.Char(string="Mobile Number", tracking=True)
    dairy_milk_prod = fields.Float(string="Dairy Milk Production (Ltr)", tracking=True)
    present_milking_cow = fields.Char(string="Present Milking Cow", tracking=True)
    account_holder_name = fields.Char(string="Account Holder Name", tracking=True)
    account_number = fields.Char(string="Account Number", tracking=True)
    bank_id = fields.Many2one('res.bank', string="Bank", tracking=True)
    branch_id = fields.Many2one('branch.configuration', string="Branch", tracking=True)
    routing_number = fields.Char(string="Routing Number", tracking=True, related='branch_id.routing_number', store=True)
    bank_attachment = fields.Binary(string="Bank Attachment")

    bkash_account_number = fields.Char(string="Bkash Account Number", tracking=True)
    bkash_account_holder_name = fields.Char(string="Bkash Account Holder Name", tracking=True)
    bkash_attachment = fields.Binary(string="Bkash Attachment")
    registration_id = fields.Many2one(comodel_name='producer.registration', string="Registration Reference", copy=False)

    def action_cancel_model_farmer_status(self):
        """Cancel model farmer status and set is_model_farmer to False"""
        for partner in self:
            if not partner.is_model_farmer:
                raise UserError(_("This partner is not a model farmer."))

            # Check if there are any active model farmer applications
            active_applications = self.env['model.farmer'].search([
                ('farmer_id', '=', partner.id),
                ('state', 'in', ['draft', 'confirmed', 'submit_for_approval'])
            ])

            if active_applications:
                raise UserError(_("Cannot cancel model farmer status. There are active model farmer applications for this partner."))

            # Set is_model_farmer to False
            partner.write({'is_model_farmer': False})

            # Log the cancellation in chatter
            partner.message_post(
                body=_("Model farmer status has been cancelled by %s") % self.env.user.name,
                message_type='notification'
            )

            # Return notification with reload
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Success'),
                    'message': _('Model farmer status has been cancelled successfully. The page will refresh.'),
                    'type': 'success',
                    'next': {'type': 'ir.actions.client', 'tag': 'reload'}
                }
            }
