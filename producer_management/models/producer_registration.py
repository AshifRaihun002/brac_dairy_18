from odoo import models, fields, api, _
from odoo.exceptions import UserError


class ProducerRegistration(models.Model):
    _name = "producer.registration"
    _description = "Producer Registration"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    def _get_default_county(self):
        bd = self.env['res.country'].sudo().search([('code', '=', 'BD')], limit=1)
        if not bd:
            return False

        return bd

    name = fields.Char(string="Reference", required=True, copy=False, readonly=True, default="New")
    producer_name = fields.Char(string="Name", required=True)
    father_husband_name = fields.Char(string="Father / Husband Name", tracking=True)
    village = fields.Char(string="Village")
    post_office = fields.Char(string="Post Office")
    upazila_id = fields.Many2one('misl.upazila', string="Upazila", tracking=True)
    district_id = fields.Many2one('misl.district', string="District", tracking=True, related='upazila_id.district_id',
                                  store=True)
    division_id = fields.Many2one('misl.division', string="Division", tracking=True, related='district_id.division_id',
                                  store=True)
    nationality = fields.Selection([
        ('bangladeshi', 'Bangladeshi'),
        ('others', 'Others')], string="Nationality", tracking=True, default='bangladeshi')
    gender = fields.Selection([
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other')], string="Gender", tracking=True)
    marital_status = fields.Selection([
        ('married', 'Married'),
        ('single', 'Single'),
        ('widowed', 'Widowed'),
    ], string="Marital Status (Producer Reg.)", tracking=True)
    nid_number = fields.Char(string="NID Number", tracking=True)
    mobile_number = fields.Char(string="Mobile Number", tracking=True)
    dairy_milk_prod = fields.Float(string="Daily Milk Production (Ltr)", tracking=True)
    present_milking_cow = fields.Char(string="Present Milking Cow", tracking=True)


    company_id = fields.Many2one('res.company', string="Chilling Center", required=True, default=lambda self: self.env.company)
    area_id = fields.Many2one('area.area', string="Area", tracking=True, related='company_id.area_id',
                              store=True)
    region_id = fields.Many2one('region.region', string="Region", tracking=True, related='area_id.region_id',
                                store=True)
    remarks = fields.Text(string="Remarks")

    bank_information = fields.Boolean(string="Bank Information", default=False)
    account_holder_name = fields.Char(string="Account Holder Name", tracking=True)
    account_number = fields.Char(string="Account Number", tracking=True)
    bank_id = fields.Many2one('res.bank', string="Producer Bank", tracking=True)
    branch_id = fields.Many2one('branch.configuration', string="Branch", tracking=True)
    routing_number = fields.Char(string="Routing Number", tracking=True, related='branch_id.routing_number', store=True)
    bank_attachment = fields.Binary(string="Bank Attachment")

    mobile_banking = fields.Boolean(string="Mobile Banking", default=False)
    bkash_account_number = fields.Char(string="Bkash Account Number", tracking=True)
    bkash_account_holder_name = fields.Char(string="Bkash Account Holder Name", tracking=True)
    bkash_attachment = fields.Binary(string="Bkash Attachment")
    nominee_attachment = fields.Binary(string="Nominee Attachment")
    nominee_name = fields.Char(string="Nominee Name", tracking=True)
    spouse_name = fields.Char(string="Spouse Name", tracking=True)
    producer_image = fields.Binary(string="Image")
    collection_point_id = fields.Many2one('stock.warehouse', string="Collection Point")

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('in_progress', 'In Progress'),
        ('approved', 'Approved'),
        ('cancel', 'Cancelled'),
    ], string="Status", default='draft', required=True, tracking=True)

    is_approved = fields.Boolean(string="Is Approved", default=False)

    producer_type = fields.Selection([
        ('sm', 'Society Manager'),
        ('farmer', 'Farmer'),
    ], string="Producer Type", tracking=True)

    approval_stage_id = fields.Many2one(
        'approval.line',
        string="Approval Stage",
        compute="_compute_approval_stage",
        store=True,
        readonly=True,
        help="Current approval stage."
    )

    survey_id = fields.Many2one('producer.survey', string="Survey")
    partner_id = fields.Many2one('res.partner', string="Partner")
    registration_approval_history_line_ids = fields.One2many(
        'producer.approval.history',
        'registration_id',
        string="Registration Approval History",
    )
    cross = fields.Integer(string="Cross", tracking=True, default=0)
    local_cows = fields.Integer(string="Local Cows", tracking=True, default=0)
    heifer = fields.Integer(string="Heifer", tracking=True, default=0)
    calf = fields.Integer(string="Calf", tracking=True, default=0)
    total_cows = fields.Integer(string="Total Cattle", compute='_compute_total_cows', store=True)
    registration_date = fields.Date(string="Registration Date", tracking=True)
    country_id = fields.Many2one('res.country', string="Country",
                                 default=_get_default_county, tracking=True)

    blood_group = fields.Selection([
        ('A+', 'A+'),
        ('A-', 'A-'),
        ('B+', 'B+'),
        ('B-', 'B-'),
        ('O+', 'O+'),
        ('O-', 'O-'),
        ('AB+', 'AB+'),
        ('AB-', 'AB-'),
    ], string="Blood Group", tracking=True)

    religion = fields.Selection([
        ('islam', 'Islam'),
        ('hindu', 'Hindu'),
        ('christian', 'Christian'),
        ('buddhism', 'Buddhism'),
        ('others', 'Others'),
    ], string="Religion", tracking=True, default='islam')

    producer_code = fields.Char(string="Producer Code", tracking=True)
    milk_sale_of_previous_company = fields.Char(string="Milk Sale of Previous Company", tracking=True)

    bulls = fields.Integer(string="Bulls", tracking=True, default=0)

    @api.constrains('bank_information', 'mobile_banking')
    def _check_bank_and_mobile_banking(self):
        for rec in self:
            if rec.bank_information and rec.mobile_banking:
                raise UserError(_("Bank Information and Mobile Banking cannot both be selected at the same time."))

    @api.onchange('producer_name')
    def onchange_producer_name(self):
        for record in self:
            if record.producer_name:
                record.account_holder_name = record.producer_name
                record.bkash_account_holder_name = record.producer_name

    @api.onchange('mobile_number')
    def onchange_mobile_number(self):
        for record in self:
            if record.mobile_number:
                record.bkash_account_number = record.mobile_number

    @api.constrains('mobile_number')
    def _check_mobile_number(self):
        for record in self:
            if record.mobile_number:
                if not record.mobile_number.isdigit():
                    raise UserError(_("Mobile number must contain only digits!"))
                if len(record.mobile_number) != 11:
                    raise UserError(_("Mobile number must be exactly 11 digits long!"))

                existing = self.sudo().search([
                    ('mobile_number', '=', record.mobile_number),
                    ('id', '!=', record.id)
                ], limit=1)
                if existing:
                    raise UserError(_("This mobile number is already registered with another producer!"))

    @api.constrains('nid_number')
    def _check_nid_number(self):
        for record in self:
            if record.nid_number:
                if not record.nid_number.isdigit():
                    raise UserError(_("NID number must contain only digits!"))
                if len(record.nid_number) not in (10, 13, 17):
                    raise UserError(_("NID number must be 10, 13, or 17 digits long!"))

    @api.depends('cross', 'local_cows', 'heifer', 'calf', 'bulls')
    def _compute_total_cows(self):
        for record in self:
            record.total_cows = record.cross + record.local_cows + record.heifer + record.calf + record.bulls

    # def action_sent_back(self, notes='', company_id=None):
    #     self.ensure_one()
    #     current_stage = self.approval_stage_id
    #
    #     first_stage = self.env['approval.line'].sudo().search([
    #         ('config_id.approval_type', '=', self.producer_type),
    #         ('sequence', '<', current_stage.sequence),
    #         ('company_id', '=', company_id or self.company_id.id),
    #     ], order='sequence asc', limit=1)
    #
    #     if not first_stage:
    #         raise UserError(_("This is the first stage, you cannot send it back further!"))
    #
    #     if first_stage and self.env.user in current_stage.user_ids:
    #         self._log_approval_history(current_stage, first_stage, note=notes)
    #         self.approval_stage_id = first_stage.id
    #         self.state = 'in_progress'
    #     else:
    #         raise UserError(_("You are not allowed to send this record back to the first stage!"))

    def action_sent_back(self, notes='', company_id=None):
        self.ensure_one()
        current_stage = self.approval_stage_id

        if current_stage and self.env.user in current_stage.user_ids:
            self._log_approval_history(current_stage, None, note=notes)
            self.approval_stage_id = False
            self.state = 'draft'
        else:
            raise UserError(_("You are not allowed to send this record back to draft!"))

    def button_sent_back(self):
        return {
            'name': "Approval Send Back",
            'type': 'ir.actions.act_window',
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'producer.send.back.wizard',
            'view_id': self.env.ref('producer_management.view_send_back_wizard_form_producer').id,
            'context': {'active_model': 'producer.registration', 'active_id': self.id, 'company_id': self.company_id.id},
            'target': 'new',
        }

    def action_view_partner(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'res.partner',
            'view_mode': 'form',
            'res_id': self.partner_id.id,
            'target': 'current',
            'context': {'create': False, 'delete': False},
        }

    def action_transfer(self):
        for rec in self:
            return {
                'name': "Producer Transfer",
                'type': 'ir.actions.act_window',
                'res_model': 'producer.transfer',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'default_producer_id': rec.id,
                    'default_from_chilling_center': rec.company_id.id,
                }
            }

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                if vals.get("producer_type") == "sm":
                    vals["name"] = self.env["ir.sequence"].next_by_code("producer.registration.sm") or "New"
                elif vals.get("producer_type") == "farmer":
                    vals["name"] = self.env["ir.sequence"].next_by_code("producer.registration.farmer") or "New"
        return super(ProducerRegistration, self).create(vals_list)

    @api.depends('producer_type')
    def _compute_approval_stage(self):
        for rec in self:
            if rec.producer_type and rec.company_id:
                approval = self.env['approval.line'].sudo().search(
                    [
                        ('approval_type', '=', rec.producer_type)
                    ],
                    order="sequence asc",
                    limit=1,
                )
                rec.approval_stage_id = approval
            else:
                rec.approval_stage_id = False

    def action_confirm(self):
        for rec in self:
            if rec.state == 'draft':
                first_stage = self.env['approval.line'].sudo().search(
                    [('approval_type', '=', rec.producer_type)],
                    order="sequence asc", limit=1)
                if not first_stage:
                    raise UserError(_("No approval stage found!"))

                rec.approval_stage_id = first_stage.id

                required_fields = [
                    'producer_image',
                    'registration_date',
                    'collection_point_id',
                    'village',
                    'post_office',
                    'upazila_id',
                    'nationality',
                    'gender',
                    'nid_number',
                    'mobile_number',
                ]

                missing_fields = []
                for field in required_fields:
                    if not rec[field]:
                        field_label = rec._fields[field].string or field
                        missing_fields.append(field_label)

                if missing_fields:
                    raise UserError(_(
                        "Please fill all the required fields:\n• %s"
                    ) % "\n• ".join(missing_fields))

                if not rec.mobile_banking and not rec.bank_information:
                    raise UserError(_("Either Mobile Banking or Bank Information must be selected!"))

                rec.state = 'confirmed'
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Success'),
                        'message': _('Congratulations! This registration has been confirmed successfully!'),
                        'type': 'success',
                        'sticky': False,
                        'next': {
                            'type': 'ir.actions.client',
                            'tag': 'soft_reload',
                        },
                    }
                }
            else:
                raise UserError("Only draft records can be confirmed.")

    def action_set_to_draft(self):
        for rec in self:
            if rec.state == 'cancel':
                rec.state = 'draft'
            else:
                raise UserError("Only cancelled records can be set to draft.")

    def action_cancel(self):
        for rec in self:
            if rec.state in ['draft', 'confirmed', 'in_progress']:
                rec.state = 'cancel'
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Danger'),
                        'message': _('This registration has been cancelled!'),
                        'type': 'danger',
                        'sticky': False,
                        'next': {
                            'type': 'ir.actions.client',
                            'tag': 'soft_reload',
                        },
                    }
                }
            else:
                raise UserError("Only draft or confirmed records can be cancelled.")

    def _log_approval_history(self, from_stage, to_stage, note=''):
        for rec in self:
            self.env['producer.approval.history'].sudo().create({
                'from_stage_id': from_stage.id if from_stage else False,
                'to_stage_id': to_stage.id if to_stage else False,
                'user_id': self.env.user.id,
                'registration_id': rec.id,
                'company_id': rec.company_id.id,
                'note': note,
                'date': fields.Datetime.now(),
            })

    def _create_partner_from_registration(self):
        for rec in self:
            if rec.partner_id:
                raise UserError(_("Producer already exists!"))

            IrConfig = self.env['ir.config_parameter'].sudo()
            payable_account_id = int(IrConfig.get_param('producer_management.farmer_payable_account_id', False))

            partner_vals = {
                'name': rec.producer_name or '',
                'company_id': rec.company_id.id or False,
                'mobile': rec.mobile_number or '',
                'active_status': 'active',
                'is_farmer': rec.producer_type == 'farmer',
                'is_society_manager': rec.producer_type == 'sm',
                'father_husband_name': rec.father_husband_name or '',
                'village': rec.village or '',
                'post_office': rec.post_office or '',
                'upazila_id': rec.upazila_id.id or False,
                'district_id': rec.district_id.id or False,
                'division_id': rec.division_id.id or False,
                'area_id': rec.area_id.id or False,
                'region_id': rec.region_id.id or False,
                'nationality': rec.nationality or 'bangladeshi',
                'gender': rec.gender or 'male',
                'marital_status': rec.marital_status or 'single',
                'nid_number': rec.nid_number or '',
                'dairy_milk_prod': rec.dairy_milk_prod or 0.0,
                'present_milking_cow': rec.present_milking_cow or '',
                'account_holder_name': rec.account_holder_name or '' if rec.bank_information else '',
                'account_number': rec.account_number or '' if rec.bank_information else '',
                'bank_id': rec.bank_id.id or False if rec.bank_information else '',
                'branch_id': rec.branch_id.id or False if rec.bank_information else '',
                'routing_number': rec.routing_number or '' if rec.bank_information else '',
                'bank_attachment': rec.bank_attachment or False,
                'nominee_attachment': rec.nominee_attachment or False,
                'nominee_name': rec.nominee_name or '',
                'spouse_name': rec.spouse_name or '',
                'bkash_account_number': rec.bkash_account_number or '' if rec.mobile_banking else '',
                'bkash_account_holder_name': rec.bkash_account_holder_name or '' if rec.mobile_banking else '',
                'bkash_attachment': rec.bkash_attachment or False,
                'registration_id': rec.id,
                'image_1920': rec.producer_image or False,
                'cross': rec.cross or 0,
                'bulls': rec.bulls or 0,
                'local_cows': rec.local_cows or 0,
                'heifer': rec.heifer or 0,
                'calf': rec.calf or 0,
                'country_id': rec.country_id.id or False,
                'collection_point_id': rec.collection_point_id.id or False,
                'property_account_payable_id': payable_account_id or False,
                'active_payment_method': 'bkash' if rec.mobile_banking else 'bank',
                'religion': rec.religion or 'islam',
                'blood_group': rec.blood_group or 'A+',
                'chilling_center_producer_code': rec.producer_code or '',
                'approved_date': fields.Date.context_today(self),
                'milk_sale_of_previous_company': rec.milk_sale_of_previous_company or ''
            }

            partner = self.env['res.partner'].sudo().create(partner_vals)
            rec.partner_id = partner.id

        return True

    def action_approve(self):
        if len(self) > 1:
            stages = self.mapped('approval_stage_id')
            if len(stages) != 1:
                raise UserError(_("You can only bulk approve records that are in the same approval stage!"))

            current_stage = stages[0]
            if not current_stage.approve_in_bulk:
                raise UserError(_("Bulk approval is not allowed for this stage. Please approve one by one."))

            if self.env.user not in current_stage.user_ids:
                raise UserError(_("You are not allowed to approve this stage."))

            for rec in self:
                next_stage = self.env['approval.line'].sudo().search([
                    ('approval_type', '=', rec.producer_type),
                    ('sequence', '>', current_stage.sequence)
                ], order='sequence', limit=1)

                if next_stage:
                    rec._log_approval_history(current_stage, next_stage)
                    rec.approval_stage_id = next_stage.id
                    rec.state = 'in_progress'
                    return {
                        'type': 'ir.actions.client',
                        'tag': 'display_notification',
                        'params': {
                            'title': _('Success'),
                            'message': _('Congratulations! This registration has been approved successfully!'),
                            'type': 'success',
                            'sticky': False,
                            'next': {
                                'type': 'ir.actions.client',
                                'tag': 'soft_reload',
                            },
                        }
                    }
                else:
                    rec._log_approval_history(current_stage, None)
                    rec.sudo().write({
                        'is_approved': True,
                        'state': 'approved',
                    })
                    rec.sudo()._create_partner_from_registration()
                    return {
                        'type': 'ir.actions.client',
                        'tag': 'display_notification',
                        'params': {
                            'title': _('Success'),
                            'message': _('Congratulations! This registration has been approved successfully!'),
                            'type': 'success',
                            'sticky': False,
                            'next': {
                                'type': 'ir.actions.client',
                                'tag': 'soft_reload',
                            },
                        }
                    }

            return True

        for rec in self:
            current_stage = rec.approval_stage_id
            next_stage = rec.env['approval.line'].sudo().search([
                ('approval_type', '=', rec.producer_type),
                ('sequence', '>', current_stage.sequence)
            ], order='sequence', limit=1)

            if next_stage and rec.env.user in current_stage.user_ids:
                rec._log_approval_history(current_stage, next_stage)
                rec.approval_stage_id = next_stage.id
                rec.state = 'in_progress'
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Success'),
                        'message': _('Congratulations! This registration has been approved successfully!'),
                        'type': 'success',
                        'sticky': False,
                        'next': {
                            'type': 'ir.actions.client',
                            'tag': 'soft_reload',
                        },
                    }
                }

            elif next_stage and rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")

            elif not next_stage and rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")

            else:
                rec._log_approval_history(current_stage, None)
                rec.sudo().write({
                    'is_approved': True,
                    'state': 'approved',
                })
                rec.sudo()._create_partner_from_registration()
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Success'),
                        'message': _('Congratulations! This registration has been approved successfully!'),
                        'type': 'success',
                        'sticky': False,
                        'next': {
                            'type': 'ir.actions.client',
                            'tag': 'soft_reload',
                        },
                    }
                }


    def unlink(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError("Only draft records can be deleted!")

        return super(ProducerRegistration, self).unlink()

