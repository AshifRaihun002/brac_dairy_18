from odoo import api, fields, models, _
from odoo.exceptions import UserError


class RawMaterialAdjustment(models.Model):
    _name = 'raw.material.adjustment'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Raw Material Adjustment'
    _order = 'id desc'

    name = fields.Char(string="Reference", readonly=True, default='New', required=True, copy=False)
    from_date = fields.Date(string="From Date", required=True, tracking=True)
    to_date = fields.Date(string="To Date", required=True, tracking=True)
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)
    is_adjusted = fields.Boolean(string="Is Adjusted", readonly=True, default=False)
    raw_material_adjustment_line_ids = fields.One2many('raw.material.adjustment.line', 'raw_material_adjustment_id',
                                                       string="Raw Material Adjustment Lines")
    state = fields.Selection([('draft', 'Draft'), ('approval_pending', 'Confirm'), ('approved', 'Approved'), ('cancel', 'Cancel')],
                             string='State', readonly=True, default='draft', tracking=True)
    accounting_date = fields.Date(string="Accounting Date", tracking=True, default=fields.Date.context_today)
    picking_ids = fields.One2many('stock.picking', 'raw_material_adjustment_id', string='Pickings')
    picking_count = fields.Integer(string="Pickings Count", compute='_compute_picking_count', store=True)
    approval_history_line_ids = fields.One2many('material.approval.history', 'material_adjustment_id',
                                                string="Approval History")
    approval_stage_id = fields.Many2one('approval.line', string="Approval Stage",
                                        domain="[('config_id.approval_type', '=', 'material_adjustment')]", readonly=True,
                                        help="Current approval stage.",
                                        default=lambda self: self.env["approval.line"].search(
                                            [('config_id.approval_type', '=', 'material_adjustment')],
                                            order="sequence asc", limit=1))
    is_approved = fields.Boolean(string="Is Approved", readonly=True, default=False,
                                 help="Indicates if the process is fully approved.")


    def _log_approval_history(self, from_stage, to_stage, notes=''):
        self.env['material.approval.history'].create({
            'name': f"Approval moved from {from_stage.name} to {to_stage.name}",
            'date': fields.Datetime.now(),
            'from_stage_id': from_stage.id,
            'to_stage_id': to_stage.id,
            'user_id': self.env.user.id,
            'material_adjustment_id': self.id,
            'notes': notes
        })

    def action_approve_stage(self):
        self.ensure_one()
        current_stage = self.approval_stage_id
        next_stage = self.env['approval.line'].search([
            ('config_id.approval_type', '=', 'material_adjustment'),
            ('sequence', '>', current_stage.sequence)
        ], order='sequence', limit=1)

        if next_stage and self.env.user in current_stage.user_ids:
            self._log_approval_history(current_stage, next_stage)
            self.approval_stage_id = next_stage.id
            self.state = 'approval_pending'
        elif next_stage and not self.env.user in current_stage.user_ids:
            raise UserError("You are not allowed to approve this stage.")
        elif not next_stage and not self.env.user in current_stage.user_ids:
            raise UserError("You are not allowed to approve this stage.")
        else:
            self.write({
                'is_approved': True,
                'state': 'approved'
            })

    def action_sent_back(self, notes=''):
        self.ensure_one()
        current_stage = self.approval_stage_id

        previous_stage = self.env['approval.line'].search([
            ('config_id.approval_type', '=', 'material_adjustment'),
            ('sequence', '<', current_stage.sequence)
        ], order='sequence DESC', limit=1)

        if not previous_stage:
            raise UserError(_("This is the first stage, you cannot send it back further."))

        if previous_stage and self.env.user in current_stage.user_ids:
            self._log_approval_history(current_stage, previous_stage, notes=notes)
            self.approval_stage_id = previous_stage.id
            self.is_approved = False
            self.state = 'approval_pending'
        else:
            raise UserError(_("You are not allowed to send this record back to the previous stage."))

    def button_sent_back(self):
        return {
            'name': "Approval Send Back",
            'type': 'ir.actions.act_window',
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'approval.sent.back.wizard.material',
            'view_id': self.env.ref('bdfp_material_adjustment.sent_back_wizard_form_material').id,
            'target': 'new',
        }

    @api.depends('picking_ids')
    def _compute_picking_count(self):
        for rec in self:
            rec.picking_count = len(rec.picking_ids) if rec.picking_ids else 0

    def action_view_pickings(self):
        self.ensure_one()
        return {
            'name': 'Adjustments',
            'view_mode': 'list,form',
            'res_model': 'stock.picking',
            'type': 'ir.actions.act_window',
            'domain': [('id', 'in', self.picking_ids.ids)],
            'context': {'create': False, 'delete': False},
        }

    @api.constrains('from_date', 'to_date')
    def _check_date_range(self):
        if self.from_date > self.to_date:
            raise UserError(_("From Date must be less than or equal to To Date"))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('raw.material.adjustment') or 'New'
        return super(RawMaterialAdjustment, self).create(vals_list)

    def button_adjustment_raw_material(self):
        inventory_location = self.env['stock.location'].sudo().search(
            [('usage', '=', 'inventory'), ('scrap_location', '=', False)], limit=1)

        if not self.accounting_date:
            raise UserError(_("Please select accounting date!"))

        for line in self.raw_material_adjustment_line_ids:
            adjustment_location = line.adjustment_location_id
            on_hand_qty = line.on_hand_qty
            adjustment_qty = line.quantity

            if on_hand_qty < adjustment_qty:
                source_location = adjustment_location.id
                destination_location = line.location_id.id
                quantity_diff = adjustment_qty - on_hand_qty

            elif on_hand_qty > adjustment_qty:
                source_location = line.location_id.id
                destination_location = adjustment_location.id
                quantity_diff = on_hand_qty - adjustment_qty

            else:
                continue

            move_lines = [(0, 0, {
                'name': line.product_id.name,
                'product_id': line.product_id.id,
                'product_uom_qty': quantity_diff,
                'quantity': quantity_diff,
                'location_id': source_location,
                'location_dest_id': destination_location,
                'raw_material_adjustment_line_id': line.id,
                'company_id': self.company_id.id
            })]

            picking_vals = {
                'move_ids_without_package': move_lines,
                'location_id': source_location,
                'location_dest_id': destination_location,
                'picking_type_id': self.env['stock.picking.type'].sudo().search(
                    [('code', '=', 'internal'), ('warehouse_id', '=', line.location_id.warehouse_id.id)],
                    limit=1).id,
                'origin': self.name,
                'scheduled_date': self.accounting_date,
                'company_id': self.company_id.id,
                'raw_material_adjustment_id': self.id
            }

            picking = self.env['stock.picking'].sudo().create(picking_vals)
            picking.sudo().with_context(force_period_date=self.accounting_date).button_validate()

            self.message_post(
                body=_("Product '%s' quantity adjusted to %s in location '%s'.") % (
                    line.product_id.display_name, adjustment_qty, line.location_id.display_name)
            )

        self.is_adjusted = True

    def button_cancel(self):
        for rec in self:
            rec.state = 'cancel'


class RawMaterialAdjustmentLine(models.Model):
    _name = 'raw.material.adjustment.line'
    _description = 'Raw Material Adjustment Line'

    raw_material_adjustment_id = fields.Many2one('raw.material.adjustment', string="Raw Material Adjustment")
    product_id = fields.Many2one('product.product', string="Product")
    quantity = fields.Float(string="Actual On hand Quantity")
    uom_id = fields.Many2one('uom.uom', related="product_id.uom_id", string="UoM")
    location_id = fields.Many2one('stock.location', string="Location", domain="[('usage', '=', 'internal'), ('company_id', '=', company_id)]")
    adjustment_location_id = fields.Many2one('stock.location', string="Adjustment Location",
                                             domain="[('usage', '=', 'inventory')]")
    user_id = fields.Many2one('res.users', string="User", default=lambda self: self.env.user)
    on_hand_qty = fields.Float(string="On Hand Quantity", compute="_compute_on_hand_qty", store=True)
    company_id = fields.Many2one('res.company', string="Company", related='raw_material_adjustment_id.company_id',
                                 store=True)

    @api.onchange('product_id')
    def _onchange_product_id(self):
        for rec in self:
            if rec.product_id:
                rec.adjustment_location_id = rec.product_id.property_stock_inventory
            else:
                rec.adjustment_location_id = False

    @api.depends('location_id', 'product_id')
    def _compute_on_hand_qty(self):
        for line in self:
            line.on_hand_qty = self.env['stock.quant'].sudo()._get_available_quantity(line.product_id,
                                                                                      line.location_id) if line.product_id else 0


class StockMove(models.Model):
    _inherit = 'stock.move'

    raw_material_adjustment_line_id = fields.Many2one('raw.material.adjustment.line', string="Raw Material Adjustment Line")
    material_consumption_line_id = fields.Many2one('material.consumption.line', string="Material Consumption Line")


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    raw_material_adjustment_id = fields.Many2one('raw.material.adjustment', string="Raw Material Adjustment")
    material_consumption_id = fields.Many2one('material.consumption', string="Material Consumption")