from odoo import models, fields, api
from odoo.exceptions import UserError


class ProducerRegistration(models.Model):
    _name = "producer.registration"
    _description = "Producer Registration"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name"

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


    company_id = fields.Many2one('res.company', string="Chilling Center", required=True)
    remarks = fields.Text(string="Remarks")

    bank_information = fields.Boolean(string="Bank Information", default=False)
    account_holder_name = fields.Char(string="Account Holder Name", tracking=True)
    account_number = fields.Char(string="Account Number", tracking=True)
    bank_id = fields.Many2one('res.bank', string="Bank", tracking=True)
    branch_id = fields.Many2one('branch.configuration', string="Branch", tracking=True)
    routing_number = fields.Char(string="Routing Number", tracking=True, related='branch_id.routing_number', store=True)
    bank_attachment = fields.Binary(string="Bank Attachment")

    mobile_banking = fields.Boolean(string="Mobile Banking", default=False)
    bkash_account_number = fields.Char(string="Bkash Account Number", tracking=True)
    bkash_account_holder_name = fields.Char(string="Bkash Account Holder Name", tracking=True)
    bkash_attachment = fields.Binary(string="Bkash Attachment")
    producer_image = fields.Binary(string="Image")

    state = fields.Selection([
        ('draft', 'Draft'),
        ('in_progress', 'In Progress'),
        ('approved', 'Approved'),
        ('confirmed', 'Confirmed'),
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
        compute="_compute_producer_type",
        store=True,
        readonly=True,
        help="Current approval stage."
    )

    farmer_ids = fields.Many2many(
        "producer.registration",
        "manager_farmer_rel",
        "manager_id",
        "farmer_id",
        string="Farmer List",
    )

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
    def _compute_producer_type(self):
        for rec in self:
            if rec.producer_type:
                approval = self.env['approval.line'].search(
                    [
                        ('config_id', '=', rec.producer_type),
                        ('company_id', '=', rec.company_id.id),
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
                rec.state = 'confirmed'
            else:
                raise UserError("Only draft records can be confirmed.")

    def action_set_to_draft(self):
        for rec in self:
            if rec.state in ['confirmed', 'cancel']:
                rec.state = 'draft'
            else:
                raise UserError("Only confirmed or cancelled records can be set to draft.")

    def action_cancel(self):
        for rec in self:
            if rec.state in ['draft', 'confirmed']:
                rec.state = 'cancel'
            else:
                raise UserError("Only draft or confirmed records can be cancelled.")

    def action_approve(self):
        for rec in self:

            rec.ensure_one()
            current_stage = rec.approval_stage_id
            next_stage = rec.env['approval.line'].search([
                ('approval_type', '=', rec.producer_type), ('company_id', '=', rec.env.company.id),
                # ('config_id.approval_subtype', '=', self.purchase_requisition_type),
                ('sequence', '>', current_stage.sequence)
            ], order='sequence', limit=1)
            if next_stage and rec.env.user in current_stage.user_ids:
                # rec._create_history_data('approval', current_stage, next_stage)
                rec.approval_stage_id = next_stage.id
                rec.state = 'confirmed'
            elif next_stage and not rec.env.user in current_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")
            elif not next_stage and not rec.env.user in current_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")
            else:
                # rec._create_history_data('approval', current_stage, next_stage)
                rec.write({
                    'is_approved': True,
                    'state': 'approved',

                })
                partner_vals = {
                    'name': rec.producer_name,
                    'company_id': rec.company_id.id,
                    'mobile': rec.mobile_number,
                    'street': rec.address,
                }


                partner = self.env['res.partner'].create(partner_vals)

