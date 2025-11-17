from odoo import api, fields, models, _
from odoo.exceptions import UserError


class MaterialConsumption(models.Model):
    _name = 'material.consumption'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Material Consumption'

    name = fields.Char(string="Reference", readonly=True, default='New', required=True, copy=False)
    from_date = fields.Date(string='From Date', tracking=True)
    to_date = fields.Date(string='To Date', tracking=True)
    material_consumption_line_ids = fields.One2many('material.consumption.line', 'consumption_id', string="Consumption Lines")
    company_id = fields.Many2one('res.company', string="Company", required=True, tracking=True,
                                         default=lambda self: self.env.company.id)
    is_adjusted = fields.Boolean(string="Is Adjusted", readonly=True, default=False)
    accounting_date = fields.Date(string="Accounting Date", tracking=True, default=fields.Date.context_today)
    state = fields.Selection([('draft', 'Draft'), ('confirm', 'Confirm'), ('done', 'Done')], string="Status", default='draft',
                             tracking=True)
    picking_ids = fields.One2many('stock.picking', 'material_consumption_id', string='Pickings')
    picking_count = fields.Integer(string="Pickings Count", compute='_compute_picking_count', store=True)
    type = fields.Selection([('fuel', 'Fuel'), ('others', 'Others')], string="Type", default='others', tracking=True)

    @api.depends('picking_ids')
    def _compute_picking_count(self):
        for rec in self:
            rec.picking_count = len(rec.picking_ids) if rec.picking_ids else 0

    def action_view_pickings(self):
        self.ensure_one()
        return {
            'name': 'Consumptions',
            'view_mode': 'list,form',
            'res_model': 'stock.picking',
            'type': 'ir.actions.act_window',
            'domain': [('id', 'in', self.picking_ids.ids)],
            'context': {'create': False, 'delete': False},
        }

    @api.constrains('from_date', 'to_date')
    def _check_date_range(self):
        if self.from_date > self.to_date:
            raise UserError(_("To Date must be greater than From Date"))

    def unlink(self):
        if self.state != 'draft':
            raise UserError(_("You can only delete draft material consumption!"))
        return super(MaterialConsumption, self).unlink()

    def button_confirm(self):
        for rec in self:
            if not rec.material_consumption_line_ids:
                raise UserError(_("Please add at least one consumption line!"))

            rec.state = 'confirm'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('material.consumption') or 'New'
        return super(MaterialConsumption, self).create(vals_list)

    def button_validate(self):
        StockPicking = self.env['stock.picking'].sudo()
        StockMove = self.env['stock.move'].sudo()

        for rec in self:
            if not rec.material_consumption_line_ids:
                raise UserError(_("No material consumption lines to process."))

            grouped_lines = {}
            for line in rec.material_consumption_line_ids:
                if not line.location_id or not line.adjustment_location_id:
                    raise UserError(_("Each line must have both a Source Location and an Adjustment Location."))
                key = (line.location_id, line.adjustment_location_id)
                grouped_lines.setdefault(key, []).append(line)

            for (source_loc, dest_loc), lines in grouped_lines.items():
                picking_type_id = source_loc.warehouse_id.int_type_id.id

                picking_vals = {
                    'picking_type_id': picking_type_id,
                    'location_id': source_loc.id,
                    'location_dest_id': dest_loc.id,
                    'origin': rec.name,
                    'company_id': rec.company_id.id,
                    'material_consumption_id': rec.id
                }
                picking = StockPicking.create(picking_vals)

                for line in lines:
                    StockMove.create({
                        'name': line.product_id.display_name,
                        'product_id': line.product_id.id,
                        'product_uom_qty': line.quantity,
                        'product_uom': line.uom_id.id,
                        'location_id': source_loc.id,
                        'location_dest_id': dest_loc.id,
                        'picking_id': picking.id,
                        'company_id': rec.company_id.id,
                        'material_consumption_line_id': line.id
                    })

                picking.sudo().button_validate()

            rec.state = 'done'
            rec.is_adjusted = True

    def button_cancel(self):
        for rec in self:
            rec.state = 'cancel'


class MaterialConsumptionLine(models.Model):
    _name = 'material.consumption.line'
    _description = 'Material Consumption Line'

    consumption_id = fields.Many2one('material.consumption', string="Consumption")
    type = fields.Selection(related='consumption_id.type', string="Type", store=True)
    product_id = fields.Many2one('product.product', string="Product")
    quantity = fields.Float(string="Consumed Quantity", default=0.0)
    uom_id = fields.Many2one('uom.uom', string="UoM", related='product_id.uom_id', store=True)
    generator_id = fields.Many2one('generator.configuration', string="Generator", )
    hours = fields.Float(string="Hours")
    # product_domain_ids = fields.Many2many('product.product', string="Product", compute='_compute_product_domain')
    location_id = fields.Many2one('stock.location', string="Location")
    adjustment_location_id = fields.Many2one('stock.location', string="Adjustment Location")
    on_hand_qty = fields.Float(string="On Hand Quantity", compute='_compute_on_hand_qty', store=True)
    company_id = fields.Many2one('res.company', string="Company", related='consumption_id.company_id', store=True)

    @api.constrains('quantity')
    def _check_quantity(self):
        for line in self:
            if line.quantity < 0:
                raise UserError("Quantity cannot be negative!")
            if line.quantity and line.on_hand_qty:
                if line.quantity > line.on_hand_qty:
                    raise UserError("Quantity cannot exceed on hand quantity!")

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

    @api.onchange('generator_id', 'hours')
    def _onchange_generator_id(self):
        for line in self:
            if line.generator_id:
                line.product_id = self.env['product.product'].sudo().search([('is_fuel', '=', True)], limit=1).id or False
            if line.generator_id and line.hours:
                line.quantity = line.generator_id.per_hour_consumption * line.hours


