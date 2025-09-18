from odoo import api, models, fields, _
from odoo.exceptions import UserError


class ResPartner(models.Model):
    _inherit = "res.partner"
    _rec_names_search = ['complete_name', 'email', 'ref', 'vat', 'company_registry', "producer_code", "mobile", "chilling_center_producer_code"]


    @api.depends('name', 'producer_code')
    def _compute_display_name(self):
        for record in self:
            name_parts = [record.name or '']
            if record.producer_code:
                name_parts.append(f"[{record.producer_code}]")
            record.display_name = ' '.join(name_parts)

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
    ], string="Marital Status (Producer)", tracking=True)
    nid_number = fields.Char(string="NID Number", tracking=True)
    mobile_number = fields.Char(string="Mobile Number", tracking=True)
    dairy_milk_prod = fields.Float(string="Dairy Milk Production (Ltr)", tracking=True)
    present_milking_cow = fields.Char(string="Present Milking Cow", tracking=True)
    account_holder_name = fields.Char(string="Account Holder Name", tracking=True)
    account_number = fields.Char(string="Account Number", tracking=True)
    bank_id = fields.Many2one('res.bank', string="Producer Bank", tracking=True)
    branch_id = fields.Many2one('branch.configuration', string="Branch", tracking=True)
    routing_number = fields.Char(string="Routing Number", tracking=True, related='branch_id.routing_number', store=True)
    bank_attachment = fields.Binary(string="Bank Attachment")

    bkash_account_number = fields.Char(string="Bkash Account Number", tracking=True)
    bkash_account_holder_name = fields.Char(string="Bkash Account Holder Name", tracking=True)
    bkash_attachment = fields.Binary(string="Bkash Attachment")
    registration_id = fields.Many2one(comodel_name='producer.registration', string="Registration Reference", copy=False)
    producer_code = fields.Char(string="Producer Code", tracking=True)
    chilling_center_producer_code = fields.Char(string="Chilling Center Producer Code", tracking=True)
    cross = fields.Integer (string="Cross", tracking=True, default=0)
    local_cows = fields.Integer (string="Local Cows", tracking=True, default=0)
    heifer = fields.Integer (string="Heifer", tracking=True, default=0)
    calf = fields.Integer (string="Calf", tracking=True, default=0)
    total_cows = fields.Integer (string="Total Cows", compute='_compute_total_cows', store=True)

    @api.depends('cross', 'local_cows', 'heifer', 'calf')
    def _compute_total_cows(self):
        for record in self:
            record.total_cows = record.cross + record.local_cows + record.heifer + record.calf

    @api.constrains('producer_code')
    def _check_producer_code(self):
        for record in self:
            if record.producer_code:
                existing_record = self.sudo().search(
                    [('producer_code', '=', record.producer_code), ('id', '!=', record.id)])
                if existing_record:
                    raise UserError(_("Producer code must be unique!"))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("is_farmer") or vals.get("is_society_manager"):
                if not vals.get("producer_code"):
                    company = vals.get("company_id") and self.env["res.company"].sudo().browse(
                        vals["company_id"]) or self.env.company

                    prefix = ''.join(word[0] for word in company.name.split() if word).upper()

                    role_suffix = ""
                    if vals.get("is_farmer"):
                        role_suffix = "FM"
                    elif vals.get("is_society_manager"):
                        role_suffix = "SM"

                    seq = self.env["ir.sequence"].next_by_code("producer.code") or "000001"

                    vals["producer_code"] = f"{prefix}-{role_suffix}-{seq}"

        return super().create(vals_list)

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
