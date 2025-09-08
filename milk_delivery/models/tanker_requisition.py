from odoo import models, fields, api, _
from odoo.exceptions import UserError


class MilkTankerRequisition(models.Model):
    _name = "milk.tanker.requisition"
    _description = "Milk Tanker Requisition"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(
        string="Requisition Reference",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New")
    )
    company_id = fields.Many2one(
        'res.company',
        string="Chilling Center",
        required=True,
    )
    date = fields.Date(
        string="Date",
        required=True,
        default=fields.Date.context_today
    )
    initiator_id = fields.Many2one(
        'res.users',
        string="Initiator",
        required=True,
        default=lambda self: self.env.user,
        readonly=True
    )
    product_id = fields.Many2one(
        'product.product',
        string="Product",
        required=True
    )
    quantity = fields.Float(
        string="Quantity / Volume",
        required=True
    )
    uom_id = fields.Many2one(
        'uom.uom',
        string="Unit of Measure",
        required=True
    )
    remarks = fields.Text(string="Remarks")

    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('approved', 'Approved'),
            ('cancel', 'Cancelled'),
        ],
        string="Status",
        default='draft',
        tracking=True
    )

    approval_stage_id = fields.Many2one(
        'approval.line',
        string="Approval Stage",
        compute="_compute_transfer_stage",
        store=True,
        readonly=True,
        help="Current approval stage."
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                # Use company_id
                company = self.env['res.company'].sudo().browse(vals.get('company_id')) or self.env.company

                # Generate prefix from company name initials
                prefix = ''.join(word[0] for word in company.name.split() if word).upper()

                # Get sequence
                seq = self.env['ir.sequence'].next_by_code('milk.tanker.requisition') or '00001'

                # Final name format
                vals['name'] = f"REQ-{prefix}-{seq}"

        return super().create(vals_list)

    @api.depends('company_id')
    def _compute_transfer_stage(self):
        for rec in self:
            if rec.company_id:
                approval = self.env['approval.line'].search(
                    [
                        ('approval_type', '=', 'milk_tanker_requisition'),
                        ('company_id', '=', rec.company_id.id),
                    ],
                    order="sequence asc",
                    limit=1,
                )
                rec.approval_stage_id = approval
            else:
                rec.approval_stage_id = False

    def action_approve(self):
        for rec in self:
            current_stage = rec.approval_stage_id
            if not current_stage:
                raise UserError(_("No approval stage configured."))

            if rec.env.user not in current_stage.user_ids:
                raise UserError(_("You are not allowed to approve this stage."))

            next_stage = self.env['approval.line'].search([
                ('approval_type', '=', 'milk_tanker_requisition'),
                ('company_id', '=', rec.company_id.id),
                ('sequence', '>', current_stage.sequence)
            ], order="sequence", limit=1)

            if next_stage:
                rec.approval_stage_id = next_stage
            else:
                rec.write({"state": "approved"})

    def action_cancel(self):
        self.write({'state': 'cancel'})

    def action_send_back(self):
        self.write({
            "state": "draft",
            "approval_stage_id": False,
        })

    def action_set_to_draft(self):
        for rec in self:
            if rec.state in ['approved', 'cancel']:
                rec.state = 'draft'
            else:
                raise UserError(_("Only approved or cancelled requisitions can be reset to draft."))

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.uom_id = self.product_id.uom_id.id
