from datetime import datetime
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class IndentProcess(models.Model):
    _name = 'indent.process'
    _description = 'Indent Process'
    _order = 'id desc'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'log.history.mixin']

    name = fields.Char(string='Indent Number', default="New", copy=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, tracking=True)
    state = fields.Selection([('draft', 'Draft'), ('approval_pending', 'Approved Pending'), ('approved', 'Approved'), ('cancel', 'Cancel')], string='Status', default='draft', tracking=True)
    requesting_user_id = fields.Many2one('hr.employee', string='Requisitioner', default=lambda self: self.env.user.employee_id, tracking=True)
    requesting_department_id = fields.Many2one(related="requesting_user_id.department_id", string='Requesting Department', tracking=True, store=True)
    indent_date = fields.Date(string='Indent Date', default=fields.Datetime.now, tracking=True)
    allowed_location_ids = fields.Many2many("stock.location", compute="_compute_allowed_locations", store=False)
    warehouse_id = fields.Many2one("stock.warehouse", string="Destination Warehouse", compute="_compute_warehouse", tracking=True, store=True)
    location_id = fields.Many2one(
        'stock.location', string='Destination Location',  tracking=True,
        domain="[('id', 'in', allowed_location_ids), '|', ('company_id', '=', False), ('company_id', '=', company_id)]"
    )
    indent_ref = fields.Char(string='Indent Reference', tracking=True)
    indent_line_ids = fields.One2many('indent.line', 'indent_id', string='Indent Lines', tracking=True)
    approval_config_id = fields.Many2one(
        'approval.config', string='Approval', tracking=True, compute='_compute_indent_approval_config', store=False,
        domain="[('approval_type', '=', 'in_pr'), ('company_id', '=', company_id)]"
    )
    stage_id = fields.Many2one(
        "approval.line", string="Approval Stage", copy=False, tracking=True,
        domain="[('config_id', '=', approval_config_id), ('config_id', '!=', False)]"
    )
    approval_history_ids = fields.One2many(
        'approval.history', 'res_id', string="Approval History",
        domain=lambda self: [('res_model', '=', self._name), ('company_id', '=', self.company_id.id)],
    )
    scheduled_date = fields.Datetime(string='Scheduled Date', tracking=True)
    responsible_person = fields.Many2one('hr.employee', string='Responsible Person', tracking=True)
    priority = fields.Selection([('low', 'Low'), ('normal', 'Normal'), ('high', 'High'), ('urgent', 'Urgent')], string='Priority', default='low', tracking=True)
    note = fields.Html(string='Note')

    def action_confirm(self):
        for rec in self:
            if not self.indent_line_ids:
                raise ValidationError(_("No Products Added to the Indent. Please Add Products to Proceed."))
            rec.write({'state': 'approval_pending'})

    def action_generate_purchase_requisition(self):
        """Generate Purchase Requisition from Indent Process lines."""
        for rec in self:
            pr_lines_vals = []
            for line in rec.indent_line_ids:
                if line.on_hand_qty > 0:
                    pr_lines_vals.append((0, 0, {
                        'product_id': line.product_id.id,
                        'specification': line.product_specification or '',
                        'product_uom_qty': line.quantity - line.on_hand_qty if line.quantity < line.on_hand_qty else line.on_hand_qty,
                        'uom_id': line.product_id.uom_id.id,
                        'price_unit': line.unit_price or 0.0,
                        'remarks': line.remarks or '',
                        'process_id': False,
                    }))

            if not pr_lines_vals:
                raise UserError(_("No lines meet the stock condition for Purchase Requisition."))

            requisition = self.env['brac.purchase.requisition'].sudo().create({
                'initiator': rec.requesting_user_id.user_id.id if rec.requesting_user_id.user_id else self.env.user.id,
                'requesting_dept': rec.requesting_department_id.id,
                'requisition_date': fields.Date.today(),
                'warehouse_id': rec.warehouse_id.id or False,
                'line_ids': pr_lines_vals,
                'indent_id': rec.id,
                'remarks': rec.note or '',
            })

            rec.indent_ref = requisition.name  # back reference if you want
            rec.message_post(body=_("Purchase Requisition %s created.") % requisition.name)

        return {
            'name': _('Purchase Requisition'),
            'type': 'ir.actions.act_window',
            'res_model': 'brac.purchase.requisition',
            'view_mode': 'list,form',
            'domain': [('indent_id', '=', self.id)],
            'target': 'current',
        }

    def action_view_purchase_requisition(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Purchase Requisition'),
            'res_model': 'brac.purchase.requisition',
            'view_mode': 'list,form',
            'domain': [('indent_id', '=', self.id)],
            'target': 'current',
        }

    def create_transfer(self):
        self.ensure_one()

        if not self.indent_line_ids:
            raise UserError(_("No lines to transfer."))

        picking_vals = {
            'origin': self.name,
            'indent_id': self.id,
            'user_id': self.responsible_person.user_partner_id.id,
            'location_id': self.location_id.id or (self.warehouse_id.lot_stock_id.id if self.warehouse_id else False),
            'location_dest_id': self.warehouse_id.lot_stock_id.id if self.warehouse_id else False,
            'picking_type_id': self.warehouse_id.int_type_id.id if self.warehouse_id and self.warehouse_id.int_type_id else False,
            'company_id': self.company_id.id,
            'scheduled_date': self.scheduled_date,
            'note': self.note,
            'move_ids_without_package': [],
        }

        move_lines = []
        for line in self.indent_line_ids:
            if line.on_hand_qty <= 0:
                continue  # Skip items with no stock
            qty_to_transfer = min(line.quantity, line.on_hand_qty)
            move_lines.append((0, 0, {
                'name': line.product_id.display_name,
                'indent_id': self.id,
                'product_id': line.product_id.id,
                'product_uom_qty': qty_to_transfer,
                'product_uom': line.product_id.uom_id.id,
                'unit_rate': line.unit_price,
                'location_id': self.warehouse_id.lot_stock_id.id if self.warehouse_id else False,
                'location_dest_id': self.location_id.id,
            }))

        if not move_lines:
            raise UserError(_("No products available in stock to transfer."))

        picking_vals['move_ids_without_package'] = move_lines

        picking = self.env['stock.picking'].create(picking_vals)

        # Open the created picking form view
        return {
            'name': _('Internal Transfer'),
            'type': 'ir.actions.act_window',
            'res_model': 'stock.picking',
            'view_mode': 'list,form',
            'res_id': picking.id,
            'domain': [('indent_id', '=', self.id)],
            'target': 'current',
        }

    def action_view_picking(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Internal Transfer'),
            'res_model': 'stock.picking',
            'view_mode': 'list,form',
            'domain': [('indent_id', '=', self.id)],
            'target': 'current',
        }

    def action_cancel(self):
        for rec in self:
            rec.write({'state': 'cancel'})

    @api.depends('warehouse_id')
    def _compute_allowed_locations(self):
        for rec in self:
            if rec.warehouse_id:
                rec.allowed_location_ids = self.env['stock.location'].search([
                    ('id', 'child_of', rec.warehouse_id.view_location_id.id),
                    ('usage', '=', 'internal')
                ])
            else:
                rec.allowed_location_ids = self.env['stock.location'].browse([])

    @api.onchange('warehouse_id')
    def _onchange_requesting_warehouse(self):
        for rec in self:
            if rec.warehouse_id:
                # rec.location_id = False
                rec.location_id = rec.warehouse_id.lot_stock_id
            else:
                rec.location_id = False

    @api.onchange('company_id')
    def _compute_warehouse(self):
        for rec in self:
            if not rec.warehouse_id:
                warehouse = self.env["stock.warehouse"].search([], order='id asc', limit=1)
                rec.warehouse_id = warehouse.id
            else:
                rec.warehouse_id = rec.warehouse_id.id

    def send_back_indent(self):
        """Open wizard to capture send-back note"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Send Back Note'),
            'res_model': 'send.back.wizard',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_note': '',
                'active_id': self.id,
                'active_model': self._name
            },
        }

    def get_current_stage_sequence(self):
        """Return the sequence of the current stage."""
        self.ensure_one()
        return self.stage_id.sequence if self.stage_id else 0

    def approve_indent(self):
        """Approve Indent with stage flow and log history"""
        self.ensure_one()
        # Validation: Must have lines
        if not self.indent_line_ids:
            raise ValidationError(_("No Products Added to the Indent. Please Add Products to Proceed."))

        # Validation: Must have approval config
        if not self.approval_config_id:
            raise ValidationError(_("No Approval Config found. Please configure approval stages first."))

        current_stage_sequence = self.get_current_stage_sequence()
        current_user_id = self.env.user.employee_id
        req_user_manager_id = self.requesting_user_id.parent_id
        req_department_id = self.requesting_department_id

        if current_user_id != req_department_id.manager_id or current_user_id != req_user_manager_id:
            raise UserError(_(
                "You are not allowed to approve this stage."
                " Only the %s department manager can approve and Requisitioner manager can approve."
            ) %req_department_id.name)

        # Find next stage
        next_stage = self.stage_id.get_next_stage(self.approval_config_id.id, current_stage_sequence, self.company_id.id)

        # Check user permission
        if next_stage and self.env.user not in self.stage_id.user_ids:
            raise UserError(_("You are not allowed to approve this stage."))

        # Log to generic approval history
        self._log_history(
            action_type='authorized',
            stage_id=self.stage_id.id,
            to_stage_id=next_stage.id if next_stage else False,
            note=_("Approved by %s") % self.env.user.name
        )

        if next_stage:
            self.write({'stage_id': next_stage.id, 'state': 'approval_pending'})
        else:
            self.write({'stage_id': self.stage_id.id, 'state': 'approved'})

    @api.onchange('approval_config_id')
    def onchange_approval_config_id(self):
        for rec in self:
            rec.stage_id = self.env["approval.line"].search([
                ('config_id', '=', rec.approval_config_id.id)
            ], limit=1).id

    @api.depends('company_id')
    def _compute_indent_approval_config(self):
        for record in self:
            approval_config = self.env["approval.config"].search([
                ('approval_type', '=', 'in_pr'),
                ('company_id', '=', record.company_id.id)
            ], limit=1)

            if approval_config:
                record.approval_config_id = approval_config
            else:
                raise UserError(_("No Approval Config found. Please configure indent approval stages first."))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _("New")) == _("New"):
                requested_date = datetime.today().date()
                new_seq = self.env['ir.sequence'].next_by_code(self._name, requested_date) or '/'
                vals['name'] = new_seq
        return super(IndentProcess, self).create(vals_list)


class IndentLine(models.Model):
    _name = 'indent.line'
    _description = 'Indent Line'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    indent_id = fields.Many2one('indent.process', string='Indent', tracking=True)
    product_id = fields.Many2one('product.product', string='Product', tracking=True)
    product_specification = fields.Text(string='Product Specification', tracking=True)
    quantity = fields.Float(string='Quantity', default=1.0, tracking=True)
    product_uom = fields.Many2one(related='product_id.uom_id.category_id', string='Unit', tracking=True)
    unit_price = fields.Float(string='Avg Unit Price', compute='_compute_available_quantity', tracking=True)
    remaining_qty = fields.Float(string='Remaining Qty', tracking=True)
    transferred_qty = fields.Float(string='Transferred Qty', tracking=True)
    on_hand_qty = fields.Float(string='Available Qty', compute="_get_on_hand_qty", store=True)
    remarks = fields.Text(string='Remarks', tracking=True)


    @api.depends('product_id')
    def _compute_available_quantity(self):
        for record in self:
            record.unit_price = record.product_id.lst_price

    @api.depends('indent_id.location_id', 'product_id')
    def _get_on_hand_qty(self):
        for rec in self:
            available_lines = self.env['stock.quant'].sudo().search(
                [('product_id', '=', rec.product_id.id), ('location_id', '=', rec.indent_id.location_id.id)]
            )
            available_qty = sum(available_lines.mapped('quantity'))
            rec.on_hand_qty = available_qty

    def action_open_quants(self):
        self.ensure_one()
        action = self.product_id.action_open_quants()
        action['name'] = _('Available Quantity')
        action['context'].update({'create': False, 'edit': False})
        return action


class ApprovalLine(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(selection_add=[('in_pr', 'Indent Process')], ondelete={'in_pr': 'set default'})

