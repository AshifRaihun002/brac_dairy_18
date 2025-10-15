from datetime import datetime
from odoo import models, fields, api, _, tools
from odoo.tools import float_round
from odoo.exceptions import ValidationError, UserError


class IndentProcess(models.Model):
    _name = 'indent.process'
    _description = 'Indent Process'
    _order = 'id desc'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'log.history.mixin', 'child.tracking.mixin']

    name = fields.Char(string='Indent Number', default="New", copy=False)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, tracking=True)
    state = fields.Selection([('draft', 'Draft'), ('approval_pending', 'Approved Pending'), ('approved', 'Approved'), ('cancel', 'Cancel')], string='Status', default='draft', tracking=True)
    requesting_user_id = fields.Many2one('hr.employee', string='Requisitioner', default=lambda self: self.env.user.employee_id, tracking=True)
    requesting_department_id = fields.Many2one('hr.department', string='Requesting Department', tracking=True)
    indent_date = fields.Date(string='Indent Date', default=fields.Datetime.now, tracking=True)
    location_id = fields.Many2one(
        'stock.location', string='Destination Location',  tracking=True,
        domain="[('usage', '=', 'internal'), '|', ('company_id', '=', False), ('company_id', '=', company_id)]"
    )
    warehouse_id = fields.Many2one('stock.warehouse', string="Destination Warehouse", tracking=True)
    concern_dept_id = fields.Many2one('hr.department', string='Submitted To', tracking=True)
    indent_ref = fields.Char(string='Indent Reference', tracking=True)
    indent_line_ids = fields.One2many('indent.line', 'indent_id', string='Indent Lines', tracking=True, copy=True)
    approval_config_id = fields.Many2one(
        'approval.config', string='Approval', tracking=True, compute='_compute_indent_approval_config', store=False,
        domain="[('approval_type', '=', 'in_pr'), ('company_id', '=', company_id)]"
    )
    stage_id = fields.Many2one(
        "approval.line", string="Approval Stage", copy=True, tracking=True,
        domain="[('config_id', '=', approval_config_id), ('config_id', '!=', False)]"
    )
    approval_history_ids = fields.One2many(
        'approval.history', 'res_id', string="Approval History",
        domain=lambda self: [('res_model', '=', self._name), ('company_id', '=', self.company_id.id)],
    )
    picking_ids = fields.One2many('stock.picking', 'indent_id', string='Picking', tracking=True)
    picking_count = fields.Integer('Picking Count', compute='_compute_picking_count')
    purchase_requisition_ids = fields.One2many(
        'brac.purchase.requisition', 'indent_id', string='Purchase Requisition ID'
    )
    purchase_requisition_count = fields.Integer('Purchase Requisition Count', compute='_compute_purchase_requisition_count')

    @api.depends('picking_ids')
    def _compute_picking_count(self):
        for rec in self:
            rec.picking_count = len(rec.picking_ids)

    @api.depends('purchase_requisition_ids')
    def _compute_purchase_requisition_count(self):
        for rec in self:
            rec.purchase_requisition_count = len(rec.purchase_requisition_ids)

    @api.onchange('location_id')
    def onchange_based_on_location_id(self):
        for rec in self:
            rec.warehouse_id = rec.location_id.warehouse_id.id

    @api.onchange('requesting_user_id')
    def onchange_based_requesting_user_id(self):
        for rec in self:
            rec.requesting_department_id = rec.requesting_user_id.department_id.id

    @api.onchange('requesting_department_id')
    def onchange_based_requesting_department_id(self):
        for rec in self:
            rec.location_id = rec.requesting_department_id.location_id.id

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
                if line.remaining_qty > 0:
                    pr_lines_vals.append((0, 0, {
                        'indent_id': rec.id,
                        'indent_line_id': line.id,
                        'product_id': line.product_id.id,
                        'specification': tools.html2plaintext(line.product_specification or ''),
                        'product_uom_qty': line.remaining_qty,
                        'uom_id': line.product_id.uom_id.id,
                        'price_unit': line.unit_price or 0.0,
                        'remarks': line.remarks or '',
                        'process_id': False,
                    }))

            if not pr_lines_vals:
                raise UserError(_("No lines meet the stock condition for Purchase Requisition."))

            # requisition = self.env['brac.purchase.requisition'].sudo().create({
            requisition = {
                'default_initiator': rec.requesting_user_id.user_id.id if rec.requesting_user_id.user_id else self.env.user.id,
                'default_requesting_dept': rec.requesting_department_id.id,
                'default_requisition_date': fields.Date.today(),
                'default_warehouse_id': rec.warehouse_id.id or False,
                'default_concern_dept': rec.concern_dept_id.id,
                'default_line_ids': pr_lines_vals,
                'default_indent_id': rec.id,
            }
            return {
                'name': _('Purchase Requisition'),
                'type': 'ir.actions.act_window',
                'res_model': 'brac.purchase.requisition',
                'view_mode': 'form',
                'domain': [('indent_id', '=', rec.id)],
                'target': 'current',
                'context': requisition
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

        move_lines = []
        for line in self.indent_line_ids:
            # if line.on_hand_qty <= 0:
            #     continue  # Skip items with no stock
            qty_to_transfer = min(line.quantity, line.on_hand_qty, line.remaining_qty)
            move_vals = {
                'name': line.product_id.display_name,
                # 'indent_id': self.id,
                # 'indent_line_id': line.id,
                'product_id': line.product_id.id,
                'product_uom_qty': qty_to_transfer,
                'product_uom': line.product_id.uom_id.id,
                # 'unit_rate': line.unit_price,
                'location_id': self.warehouse_id.lot_stock_id.id if self.warehouse_id else False,
                'location_dest_id': self.location_id.id,
            }

            # Only include custom fields if your stock.move has them
            if 'indent_id' in self.env['stock.move']._fields:
                move_vals['indent_id'] = self.id
            if 'indent_line_id' in self.env['stock.move']._fields:
                move_vals['indent_line_id'] = line.id
            if 'unit_rate' in self.env['stock.move']._fields:
                move_vals['unit_rate'] = line.unit_price

            move_lines.append((0, 0, move_vals))

        if not move_lines:
            raise UserError(_("No products available in stock to transfer."))

        picking_vals = {
            'origin': self.name,
            'partner_id': self.requesting_user_id.user_partner_id.id,
            'indent_id': self.id,
            'location_id': self.concern_dept_id.location_id.id if self.concern_dept_id else False,
            'location_dest_id': self.location_id.id if self.location_id else False,
            'picking_type_id': self.warehouse_id.int_type_id.id if self.warehouse_id and self.warehouse_id.int_type_id else False,
            'company_id': self.company_id.id,
            'move_ids_without_package': move_lines,
        }

        # picking_vals['default_move_ids_without_package'] = move_lines

        picking = self.env['stock.picking'].sudo().create(picking_vals)

        # Open the created picking form view
        return {
            'name': _('Internal Transfer'),
            'type': 'ir.actions.act_window',
            'res_model': 'stock.picking',
            'view_mode': 'form',
            'res_id': picking.id,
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
        current_user = self.env.user.employee_id
        req_user_manager = self.requesting_user_id.parent_id
        req_department = self.requesting_department_id

        if current_user != req_department.manager_id and current_user != req_user_manager:
            raise UserError(_("Only line manager can approve."))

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
    _inherit = ['mail.thread', 'mail.activity.mixin', 'child.tracking.mixin']
    _parent_tracking_field = 'indent_id'

    indent_id = fields.Many2one('indent.process', string='Indent', tracking=True)
    product_id = fields.Many2one('product.product', string='Product', tracking=True)
    product_specification = fields.Html(string='Product Specification')
    quantity = fields.Float(string='Quantity', default=1.0, tracking=True)
    product_uom = fields.Many2one('uom.uom', string='Unit', tracking=True)
    unit_price = fields.Float(string='Last PO Unit Price', tracking=True)
    transferred_qty = fields.Float(string='Issue Qty', compute='_compute_transferred_qty', store=False, tracking=False)
    remaining_qty = fields.Float(string='Remaining Qty', tracking=True, compute='_compute_remaining_qty', store=False)
    on_hand_qty = fields.Float(string='Available Qty', compute="_get_on_hand_qty", store=False)
    remarks = fields.Text(string='Remarks', tracking=True)

    @api.onchange('product_id')
    def onchange_based_product_id(self):
        for rec in self:
            rec.product_specification = rec.product_id.product_tmpl_id.description
            rec.product_uom = rec.product_id.uom_id.id

    @api.depends('indent_id')
    def _compute_transferred_qty(self):
        StockMove = self.env['stock.move']
        for line in self:
            total_done = 0.0

            if not line.indent_id or not line.product_id:
                line.transferred_qty = 0.0
                continue

            # Find all stock moves related to this indent line
            moves = StockMove.search([
                ('indent_id', '=', line.indent_id.id),
                ('product_id', '=', line.product_id.id),
                ('state', '=', 'done'),
            ])

            for move in moves:
                if move.origin_returned_move_id and move.picking_id.picking_type_id.code == 'internal':
                    # Return move → subtract from transferred
                    total_done -= move.quantity
                elif move.picking_id.picking_type_id.code == 'internal':
                    # Normal internal transfer (out) → add
                    total_done += move.quantity

            line.transferred_qty = min(total_done, line.quantity)

    @api.depends('quantity', 'transferred_qty')
    def _compute_remaining_qty(self):
        for line in self:
            remaining = line.quantity - line.transferred_qty
            line.remaining_qty = max(remaining, 0.0)

    @api.onchange('product_id')
    def _onchange_available_quantity(self):
        for rec in self:
            domain = [('company_id', '=', self.env.company.id)]
            if rec.product_id:
                domain.append(('product_id', '=', rec.product_id.id))
            po_line_id = self.env['purchase.order.line'].search(domain, order='id desc', limit=1)
            rec.unit_price = po_line_id.price_unit or 0.0

    @api.depends('indent_id.location_id', 'product_id')
    def _get_on_hand_qty(self):
        for rec in self:
            available_lines = self.env['stock.quant'].sudo().search(
                [('product_id', '=', rec.product_id.id), ('location_id', '=', rec.indent_id.concern_dept_id.location_id.id)]
            )
            available_qty = sum(available_lines.mapped('available_quantity'))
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

