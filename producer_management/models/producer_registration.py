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
    address = fields.Text(string="Address", required=True)
    company_id = fields.Many2one('res.company', string="Chilling Center", required=True)
    mobile_number = fields.Char(string="Mobile Number", required=True)
    animal_info = fields.Text(string="Animal Information", required=True)

    village = fields.Char(string="Village")
    present_milking_cow = fields.Integer(string="Present Milking Cow")
    present_dairy_milk_prod = fields.Float(string="Present Dairy Milk Prod (Ltr)")
    milk_sale_info = fields.Float(string="Milk Sale Info")
    avg_price_per_ltr = fields.Float(string="Avg. Getting Price Per Ltr")
    distance_chilling_center = fields.Float(string="Distance of Chilling Center")
    remarks = fields.Text(string="Remarks")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('approved', 'Approved'),
        ('cancel', 'Cancelled'),
    ], string="Status", default='draft', required=True, tracking=True)
    is_approved = fields.Boolean(string="Is Approved", default=False)

    producer_type = fields.Selection([
        ('sm', 'Society Manager'),
        ('farmer', 'Farmer'),
    ], string="Producer Type")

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

