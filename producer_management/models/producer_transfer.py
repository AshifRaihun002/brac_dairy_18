from odoo import models, fields, api
from odoo.exceptions import UserError


class ProducerTransfer(models.Model):
    _name = "producer.transfer"
    _description = "Producer Transfer"
    _rec_name = "producer_id"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    producer_id = fields.Many2one(
        "producer.registration",
        string="Producer (SM/Farmer)",
        required=True
    )

    company_id = fields.Many2one(
        "res.company",
        string="Current Chilling Center",
        compute="_compute_company_id",
        store=True,
        readonly=True
    )

    new_chilling_center_id = fields.Many2one(
        "res.company",
        string="Transferred To Chilling Center",
        required=True
    )

    transfer_date = fields.Date(
        string="Transfer Date",
        default=fields.Date.context_today,
        required=True
    )

    remarks = fields.Text(string="Remarks")

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('approved', 'Approved'),
        ('done', 'Transferred'),
        ('cancel', 'Cancelled'),
    ], default='draft', string="Status", tracking=True)

    is_approved = fields.Boolean(string="Is Approved", default=False)

    approval_stage_id = fields.Many2one(
        'approval.line',
        string="Approval Stage",
        compute="_compute_transfer_stage",
        store=True,
        readonly=True,
        help="Current approval stage."
    )

    @api.depends('producer_id')
    def _compute_company_id(self):
        for record in self:
            record.company_id = record.producer_id.company_id if record.producer_id else False

    @api.depends('company_id')
    def _compute_transfer_stage(self):
        for rec in self:
            if rec.company_id:
                approval = self.env['approval.line'].search(
                    [
                        ('approval_type', '=', 'pt'),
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
                raise UserError("Only draft transfers can be confirmed.")

    def action_set_to_draft(self):
        for rec in self:
            if rec.state in ['confirmed', 'cancel']:
                rec.state = 'draft'
            else:
                raise UserError("Only confirmed or cancelled transfers can be reset to draft.")

    def action_cancel(self):
        for rec in self:
            if rec.state in ['draft', 'confirmed']:
                rec.state = 'cancel'
            else:
                raise UserError("Only draft or confirmed transfers can be cancelled.")

    def action_approve(self):
        for rec in self:
            rec.ensure_one()
            current_stage = rec.approval_stage_id
            next_stage = rec.env['approval.line'].search([
                ('approval_type', '=', 'pt'),
                ('company_id', '=', rec.env.company.id),
                ('sequence', '>', current_stage.sequence)
            ], order='sequence', limit=1)

            if next_stage and rec.env.user in current_stage.user_ids:
                rec.approval_stage_id = next_stage.id
                rec.state = 'confirmed'
            elif next_stage and rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")
            elif not next_stage and rec.env.user not in current_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")
            else:
                rec.write({
                    'is_approved': True,
                    'state': 'approved'
                })

    def action_transfer(self):
        for rec in self:
            if rec.state != 'approved':
                raise UserError("You must approve the transfer before completing it.")
            rec.producer_id.company_id = rec.new_chilling_center_id
            rec.state = "done"
