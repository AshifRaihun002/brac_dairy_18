from odoo import models, fields, api, _
from odoo.exceptions import UserError
import re


class MilkTankerRequisition(models.Model):
    _name = "milk.tanker.requisition"
    _description = "Milk Tanker Requisition"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "id desc"

    def _get_default_product(self):
        milk_product = self.env['product.product'].sudo().search([('is_milk', '=', True)], limit=1)
        if not milk_product:
            raise UserError(_("Please create a milk product first!"))

        return milk_product

    name = fields.Char(
        string="Requisition Reference",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New")
    )
    region_id = fields.Many2one(
        'region.region',
        string="Region",
        required=True,
        tracking=True
    )
    area_id = fields.Many2one(
        'area.area',
        string="Area",
        required=True,
        domain="[('region_id', '=', region_id)]",
        tracking=True
    )
    company_id = fields.Many2one(
        'res.company',
        string="Chilling Center",
        required=True,
        default=lambda self: self.env.company,
    )

    @api.onchange('region_id')
    def _onchange_region_id(self):
        """Reset area and company when region changes"""
        if self.region_id:
            # Reset area if it doesn't belong to the new region
            if self.area_id and self.area_id.region_id != self.region_id:
                self.area_id = False
                # self.company_id = False
        else:
            self.area_id = False
            # self.company_id = False

    # @api.onchange('area_id')
    # def _onchange_area_id(self):
    #     """Reset company when area changes"""
    #     if self.area_id:
    #         # Reset company if it doesn't belong to the new area
    #         if self.company_id and self.company_id.area_id != self.area_id:
    #             self.company_id = False
    #     else:
    #         self.company_id = False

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
        required=True,
        default=_get_default_product
    )
    quantity = fields.Float(
        string="Quantity / Volume",
        required=True
    )
    #
    # current_stock = fields.Float(
    #     string="Current Stock",
    #     compute="_compute_current_stock",
    #     default=0.0,
    # )

    # @api.depends('product_id', 'company_id')
    # def _compute_current_stock(self):
    #     for rec in self:
    #         locations = self.env['stock.location'].sudo().search([('usage', '=', 'internal'), ('company_id', '=', rec.company_id.id)])
    #         quants = self.env['stock.quant'].sudo().search([('product_id', '=', rec.product_id.id), ('location_id', 'in', locations.ids)])
    #         if quants:
    #             rec.current_stock = sum(quants.mapped('quantity'))
    #         else:
    #             rec.current_stock = 0.0

    # @api.onchange('product_id', 'company_id')
    # def _onchange_product_id(self):
    #     for rec in self:
    #         locations = self.env['stock.location'].sudo().search(
    #             [('usage', '=', 'internal'), ('company_id', '=', rec.company_id.id)])
    #         quants = self.env['stock.quant'].sudo().search(
    #             [('product_id', '=', rec.product_id.id), ('location_id', 'in', locations.ids)])
    #         if quants:
    #             rec.current_stock = sum(quants.mapped('quantity'))
    #         else:
    #             rec.current_stock = 0.0

    @api.constrains('quantity')
    def _check_quantity_positive(self):
        for rec in self:
            if rec.quantity <= 0:
                raise UserError(_("Milk quantity should be greater than zero and less than current stock!"))

    
    uom_id = fields.Many2one(
        'uom.uom', default=lambda self: self.env.ref('uom.product_uom_litre', raise_if_not_found=False),
        string="Unit of Measure", readonly=True,
        required=True
    )
    remarks = fields.Text(string="Remarks")

    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('confirmed', 'Confirmed'),
            ('approved', 'Approved'),
            ('transferred', 'Transferred'),
            ('trip_confirmed', 'Trip Confirmed'),
            ('trip_started', 'Trip Started'),
            ('cancel', 'Cancelled'),
        ],
        string="Status",
        default='draft',
        tracking=True
    )

    # Fleet Information
    # tanker_allocated = fields.Boolean(string="Tanker Allocated", default=False)
    # tanker_id = fields.Many2one('fleet.vehicle', string="Tanker No")
    # driver_id = fields.Many2one('res.partner', string="Driver", related='tanker_id.driver_id', store=True)
    # driver_contact = fields.Char(string="Driver Contact", related='driver_id.phone', store=True)

    approval_stage_id = fields.Many2one(
        'approval.line',
        string="Approval Stage",
        compute="_compute_transfer_stage",
        store=True,
        readonly=True,
        help="Current approval stage."
    )

    approval_history_ids = fields.One2many(
        'approval.history',
        'tanker_requisition_id',
        # domain=lambda self: [('res_model', '=', 'milk.tanker.requisition')],
        string="Approval History",
        readonly=True
    )

    # Milk Transfer Information
    milk_transfer_ids = fields.One2many('milk.transfer', 'tanker_requisition_id', string="Milk Transfers")
    has_milk_transfers = fields.Boolean(string="Has Transfers", compute='_compute_has_milk_transfers', store=True)

    @api.depends('milk_transfer_ids')
    def _compute_has_milk_transfers(self):
        for record in self:
            record.has_milk_transfers = len(record.milk_transfer_ids) > 0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                # Get company for potential company-specific sequence
                company = self.env['res.company'].sudo().browse(vals.get('company_id')) or self.env.company
                clean_name = re.sub(r'[^\w\s]', ' ', company.name)
                words = [word.strip() for word in clean_name.split() if word.strip()]
                # Generate company prefix from company name initials
                company_prefix = ''.join(word[0].upper() for word in words if word)

                # Get the base sequence number with date formatting
                seq = self.env['ir.sequence'].next_by_code('milk.tanker.requisition') or 'REQ-202509-0001'

                # Replace the REQ prefix with REQ-{company_prefix} in the sequence
                if seq.startswith('REQ-'):
                    vals['name'] = seq.replace('REQ-', f'REQ-{company_prefix}-', 1)
                else:
                    # Fallback if sequence format is unexpected
                    vals['name'] = f"REQ-{company_prefix}-{seq}"

        return super().create(vals_list)

    @api.depends('company_id')
    def _compute_transfer_stage(self):
        for rec in self:
            if rec.company_id:
                approval = self.env['approval.line'].search(
                    [
                        ('approval_type', '=', 'milk_tanker_requisition'),
                        ('company_id', '=', rec.env.company.id),
                    ],
                    order="sequence asc",
                    limit=1,
                )
                rec.approval_stage_id = approval
            else:
                rec.approval_stage_id = False

    def action_confirm(self):
        """Confirm the requisition - moves from draft to confirmed state"""
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_("Only draft requisitions can be confirmed."))

            rec.write({'state': 'confirmed'})
            rec._log_history(action_type='confirmed', note="Requisition confirmed.")

    def action_approve(self):
        for rec in self:
            # Only allow approval from confirmed state
            if rec.state != 'confirmed':
                raise UserError(_("Only confirmed requisitions can be approved."))

            current_stage = rec.approval_stage_id
            if not current_stage:
                raise UserError(_("No approval stage configured."))

            if rec.env.user not in current_stage.user_ids:
                raise UserError(_("You are not allowed to approve this stage."))

            next_stage = self.env['approval.line'].search([
                ('approval_type', '=', 'milk_tanker_requisition'),
                # ('company_id', '=', rec.company_id.id),
                ('sequence', '>', current_stage.sequence)
            ], order="sequence", limit=1)

            if next_stage:
                rec.approval_stage_id = next_stage
                rec._log_history(action_type='authorized', stage_id=current_stage.id, to_stage_id=next_stage.id,
                                 note=f"Requisition moved to stage: {next_stage.name}.")
            else:
                rec.write({"state": "approved"})
                rec._log_history(action_type='authorized', note="Requisition approved.")

    def action_cancel(self):
        self.write({'state': 'cancel'})
        self._log_history(action_type='cancel', note="Requisition cancelled.")

    def action_send_back(self):
        """Send Back to previous approval stage"""
        for rec in self:
            # Only allow send back from confirmed state (not from approved)
            if rec.state != 'confirmed':
                raise UserError(_("Only confirmed requisitions can be sent back."))

            current_stage = rec.approval_stage_id
            if not current_stage:
                raise UserError(_("No approval stage configured."))

            if rec.env.user not in current_stage.user_ids:
                raise UserError(_("You are not allowed to send back this stage."))

            # Find the first approval stage to check if we're already at the beginning
            first_stage = self.env['approval.line'].search([
                ('approval_type', '=', 'milk_tanker_requisition'),
                # ('company_id', '=', rec.company_id.id)
            ], order="sequence asc", limit=1)

            # If we're already at the first stage, cannot send back further
            if current_stage == first_stage:
                raise UserError(_("Cannot send back further. This is already the first approval stage."))

        # Open the send back wizard
        return {
            'name': 'Send Back',
            'type': 'ir.actions.act_window',
            'res_model': 'tanker.send.back.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'active_model': self._name,
                'active_id': self.id,
            }
        }

    def action_sent_back(self, notes='', company_id=None):
        """Actual send back logic called from wizard"""
        for rec in self:
            # Only allow send back from confirmed state (not from approved)
            if rec.state != 'confirmed':
                raise UserError(_("Only confirmed requisitions can be sent back."))

            current_stage = rec.approval_stage_id
            if not current_stage:
                raise UserError(_("No approval stage configured."))

            if rec.env.user not in current_stage.user_ids:
                raise UserError(_("You are not allowed to send back this stage."))

            # Find previous stage to send back to
            previous_stage = self.env['approval.line'].search([
                ('approval_type', '=', 'milk_tanker_requisition'),
                # ('company_id', '=', rec.company_id.id),
                ('sequence', '<', current_stage.sequence)
            ], order="sequence desc", limit=1)

            if previous_stage:
                # Move to previous approval stage (keep state as 'confirmed')
                note_text = f'Requisition sent back to stage: {previous_stage.name}'
                if notes:
                    note_text += f' - {notes}'
                rec.approval_stage_id = previous_stage
                rec._log_history(action_type='sent_back', stage_id=current_stage.id, to_stage_id=previous_stage.id, note=note_text)
            else:
                # If no previous stage, send back to draft state
                # Find the first stage to allow reconfirmation
                first_stage = rec.env['approval.line'].search([
                    ('approval_type', '=', 'milk_tanker_requisition'),
                    # ('company_id', '=', rec.company_id.id)
                ], order="sequence asc", limit=1)

                note_text = f'Requisition sent back to draft stage'
                if notes:
                    note_text += f' - {notes}'
                rec.write({
                    'state': 'draft',
                    'approval_stage_id': first_stage.id if first_stage else False
                })
                rec._log_history(action_type='sent_back', stage_id=current_stage.id, to_stage_id=first_stage.id if first_stage else None, note=note_text)

    def action_set_to_draft(self):
        for rec in self:
            if rec.state in ['confirmed', 'cancel']:
                rec.state = 'draft'
                first_stage = self.env['approval.line'].search([
                    ('approval_type', '=', 'milk_tanker_requisition'),
                    # ('company_id', '=', rec.company_id.id)
                ], order="sequence asc", limit=1)
                rec.approval_stage_id = first_stage
                rec._log_history(action_type='draft', to_stage_id=first_stage.id if first_stage else None,
                                 note="Requisition reset to draft.")
            else:
                raise UserError(_("Only approved or cancelled requisitions can be reset to draft."))

    def action_create_milk_transfer(self):
        """Create a milk transfer from approved requisition"""
        for rec in self:
            if rec.state not in ('approved','trip_confirmed'):
                raise UserError(_("Only approved requisitions can create milk transfers."))

            # if not rec.tanker_id:
            #     raise UserError(_("Please assign a tanker before creating milk transfer."))
            #
            # if not rec.driver_id:
            #     raise UserError(_("Please assign a driver before creating milk transfer."))

            # Create milk transfer record
            transfer_vals = {
                'tanker_requisition_id': rec.id,
                'region_id': rec.region_id.id,
                'area_id': rec.area_id.id,
                'chilling_center_id': rec.company_id.id,
                'requisition_qty': rec.quantity,
                'requisition_uom_id': rec.uom_id.id,
                'transfer_date': rec.date,
                'tanker_in_time': fields.Datetime.now(),
            }

            milk_transfer = self.env['milk.transfer'].create(transfer_vals)

            # Return action to open the created milk transfer
            return {
                'type': 'ir.actions.act_window',
                'name': _('Milk Transfer'),
                'res_model': 'milk.transfer',
                'res_id': milk_transfer.id,
                'view_mode': 'form',
                'target': 'current',
            }

    # @api.onchange('product_id')
    # def _onchange_product_id(self):
    #     if self.product_id:
    #         self.uom_id = self.product_id.uom_id.id

    def action_view_milk_transfer(self):
        """View the milk transfers created from this requisition"""
        if not self.milk_transfer_ids:
            raise UserError(_("No milk transfers found for this requisition."))

        if len(self.milk_transfer_ids) == 1:
            # Single transfer - show form view
            return {
                'type': 'ir.actions.act_window',
                'name': _('Milk Transfer'),
                'res_model': 'milk.transfer',
                'res_id': self.milk_transfer_ids.id,
                'view_mode': 'form',
                'target': 'current',
            }
        else:
            # Multiple transfers - show list view
            return {
                'type': 'ir.actions.act_window',
                'name': _('Milk Transfers'),
                'res_model': 'milk.transfer',
                'domain': [('id', 'in', self.milk_transfer_ids.ids)],
                'view_mode': 'list,form',
                'target': 'current',
                'context': {
                    'default_tanker_requisition_id': self.id,
                }
            }

    def _log_history(self, action_type, stage_id=None, to_stage_id=None, note=''):
        history_vals = {
            'res_model': 'milk.tanker.requisition',
            'res_id': self.id,
            'tanker_requisition_id': self.id,
            'stage_id': stage_id if stage_id else self.approval_stage_id.id,
            'to_stage_id': to_stage_id if to_stage_id else self.approval_stage_id.id,
            'user_id': self.env.user.id,
            'action_type': action_type,
            'note': note,
        }
        self.env['approval.history'].create(history_vals)
