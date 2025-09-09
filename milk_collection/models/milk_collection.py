from odoo import api, fields, models, _
from odoo.exceptions import UserError


class MilkCollection(models.Model):
    _name = 'milk.collection'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Milk Collection'
    _order = 'date desc'

    name = fields.Char(string='Milk Collection Reference', required=True, default='New', readonly=True, copy=False)
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today, tracking=True)
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center", required=True, tracking=True,
                                         domain=[('is_chilling_center', '=', True)],
                                         default=lambda self: self.env.company.id)
    area_id = fields.Many2one('area.area', string="Area", related='chilling_center_id.area_id', store=True)
    region_id = fields.Many2one('region.region', string="Region", related='area_id.region_id', store=True)
    shift = fields.Selection([('am', 'AM'), ('pm', 'PM')], string="Shift", tracking=True)
    milk_collection_line_ids = fields.One2many('milk.collection.line', 'milk_collection_id', string="Milk Collection Lines")
    state = fields.Selection([('draft', 'Draft'), ('confirm', 'Confirm')], string="State", default='draft', tracking=True)

    total_milk_quantity = fields.Float(string="Total Milk Quantity", compute="_compute_total_amount", store=True)
    avg_fat = fields.Float(string="Average Fat", compute="_compute_total_amount", store=True)
    avg_clr = fields.Float(string="Average CLR", compute="_compute_total_amount", store=True)
    avg_snf = fields.Float(string="Average SNF", compute="_compute_total_amount", store=True)
    avg_price = fields.Float(string="Average Price", compute="_compute_total_amount", store=True)
    total_price = fields.Float(string="Total Price", compute="_compute_total_amount", store=True)
    avg_rate = fields.Float(string="Average Rate", compute="_compute_total_amount", store=True)
    total_number_of_can = fields.Float(string="Total Number of Can", compute="_compute_total_amount", store=True)
    chemical_consumption_line_ids = fields.One2many('milk.chemical.consumption.line', 'collection_id',
                                                    string="Chemical Consumption Lines")
    volume_consumption_line_ids = fields.One2many('milk.volume.chemical.consumption.line', 'collection_id',
                                                  string="Volume Consumption Lines")
    stock_picking_ids = fields.One2many('stock.picking', 'milk_collection_id', string="Transfers")

    @api.depends('milk_collection_line_ids.quantity',
                 'milk_collection_line_ids.fat',
                 'milk_collection_line_ids.clr',
                 'milk_collection_line_ids.snf',
                 'milk_collection_line_ids.rate_per_ltr',
                 'milk_collection_line_ids.amount',
                 'milk_collection_line_ids.total_can')
    def _compute_total_amount(self):
        for rec in self:
            lines = rec.milk_collection_line_ids
            total_qty = sum(lines.mapped('quantity')) or 0
            total_amt = sum(lines.mapped('amount')) or 0
            total_can = sum(lines.mapped('total_can')) or 0

            rec.total_milk_quantity = total_qty
            rec.total_price = total_amt
            rec.total_number_of_can = total_can
            rec.avg_fat = (sum(l.fat * l.quantity for l in lines) / total_qty) if total_qty else 0.0
            rec.avg_clr = (sum(l.clr * l.quantity for l in lines) / total_qty) if total_qty else 0.0
            rec.avg_snf = (sum(l.snf * l.quantity for l in lines) / total_qty) if total_qty else 0.0
            rec.avg_rate = (total_amt / total_qty) if total_qty else 0.0
            rec.avg_price = (sum(l.rate_per_ltr for l in lines) / len(lines)) if lines else 0.0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            chilling_center_id = vals.get('chilling_center_id') or self.env.company.id
            collection_date = vals.get('date') or fields.Date.context_today(self)

            cleaning_exists = self.env['milk.cleaning'].sudo().search_count([
                ('date', '=', collection_date),
                ('chilling_center_id', '=', chilling_center_id),
                ('state', '=', 'submit')
            ])

            if not cleaning_exists:
                raise UserError(_("Please enter the milk cleaning record for the selected date."))

            chilling_center = self.env['res.company'].sudo().browse(chilling_center_id) or self.env.company
            chemical_consumption = chilling_center.active_chemical_consumption_id
            if not chemical_consumption:
                raise UserError(_("Please set Chemical Consumption in Configuration!"))

            chemical_lines = []
            for line in chemical_consumption.consumption_line_ids:
                chemical_lines.append((0, 0, {
                    'consumption_line_id': line.id,
                    'name': line.name,
                    'product_id': line.product_id.id,
                }))
            vals['chemical_consumption_line_ids'] = chemical_lines

            if vals.get('name', 'New') == 'New':
                company = self.env['res.company'].sudo().browse(chilling_center_id)
                prefix = ''.join(word[0].upper() for word in company.name.split() if word)
                seq = self.env['ir.sequence'].next_by_code('milk.collection') or '0000'
                vals['name'] = f"{prefix}-{seq}"

        return super(MilkCollection, self).create(vals_list)

    def unlink(self):
        for rec in self:
            if rec.state == 'submit':
                raise UserError(_('You can not delete any submitted record!'))

        return super(MilkCollection, self).unlink()

    def button_confirm(self):
        self.ensure_one()
        StockPicking = self.env['stock.picking'].sudo()

        if self.state != 'draft':
            raise UserError(_("Only draft records can be confirmed."))

        milk_moves = []
        for line in self.milk_collection_line_ids:
            if line.quantity > 0:
                milk_moves.append((0, 0, {
                    'name': f"Milk Collection - {line.partner_id.name}",
                    'milk_collection_line_id': line.id,
                    'product_id': line.product_id.id,
                    'product_uom_qty': line.quantity,
                    'quantity': line.quantity,
                    'product_uom': line.uom_id.id,
                    # 'location_id': self.chilling_center_id.stock_location_source_id.id,
                    # 'location_dest_id': self.chilling_center_id.stock_location_dest_id.id,
                }))

        if milk_moves:
            collection_picking = StockPicking.create({
                'picking_type_id': self.env.ref('stock.picking_type_in').id,
                'origin': self.name,
                'move_ids_without_package': milk_moves,
                'milk_collection_id': self.id
            })

            collection_picking.button_validate()

        chemical_moves = []
        for line in self.chemical_consumption_line_ids:
            if line.quantity > 0:
                chemical_moves.append((0, 0, {
                    'name': f"Chemical Consumption - {line.product_id.name}",
                    'product_id': line.product_id.id,
                    'product_uom_qty': line.quantity,
                    'quantity': line.quantity,
                    'product_uom': line.uom_id.id,
                    # 'location_id': self.chilling_center_id.stock_location_dest_id.id,
                    # 'location_dest_id': self.env.ref('stock.stock_location_stock').id,
                }))

        if chemical_moves:
            consumption_picking = StockPicking.create({
                'picking_type_id': self.env.ref('stock.picking_type_out').id,
                'origin': self.name,
                'move_ids_without_package': chemical_moves,
                'milk_collection_id': self.id
            })

            consumption_picking.button_validate()

        self.state = 'confirm'


class MilkCollectionLine(models.Model):
    _name = 'milk.collection.line'
    _description = 'Milk Collection Line'

    def _get_default_product(self):
        milk_product = self.env['product.product'].sudo().search([('is_milk', '=', True)], limit=1)
        if not milk_product:
            raise UserError(_("Please create a milk product first!"))

        return milk_product

    milk_collection_id = fields.Many2one('milk.collection', string="Milk Collection", ondelete='cascade')
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center",
                                         related='milk_collection_id.chilling_center_id', store=True)
    partner_id = fields.Many2one('res.partner', string="Producer", required=True)
    producer_code = fields.Char(string="Producer Code", related='partner_id.producer_code', store=True)
    total_can = fields.Float(string="Total Can", default=0.0)
    product_id = fields.Many2one('product.product', string="Product", required=True, default=_get_default_product)
    uom_id = fields.Many2one('uom.uom', string="UoM", related='product_id.uom_id', store=True)
    quantity = fields.Float(string="Milk Quantity", required=True)
    fat = fields.Float(string="Fat", required=True)
    clr = fields.Float(string="CLR", required=True)
    snf = fields.Float(string="SNF", compute='_compute_snf', store=True)
    rate_per_ltr = fields.Float(string="Rate Per Ltr", compute='_compute_rate_per_ltr', store=True, default=0.0)
    amount = fields.Float(string="Total Amount", compute='_compute_amount', store=True)
    comments = fields.Text(string="Comments")

    @api.depends('fat', 'clr', 'chilling_center_id.active_price_chart_id')
    def _compute_rate_per_ltr(self):
        for line in self:
            chart = line.chilling_center_id.active_price_chart_id
            if chart:
                match = chart.line_ids.filtered(lambda l: l.fat == line.fat and l.clr == line.clr)
                if match:
                    line.rate_per_ltr = match.price
                else:
                    closest = min(chart.line_ids, key=lambda l: abs(l.fat - line.fat) + abs(
                        l.clr - line.clr)) if chart.line_ids else None
                    if closest:
                        line.rate_per_ltr = closest.price
            else:
                raise UserError(_("Please set the price chart in the company settings first!"))

    @api.depends('fat', 'clr')
    def _compute_snf(self):
        for line in self:
            if line.fat and line.clr:
                line.snf = (line.fat / 5.0) + (line.clr / 4.0) + 0.14
            else:
                line.snf = 0.0

    @api.depends('quantity', 'rate_per_ltr')
    def _compute_amount(self):
        for line in self:
            line.amount = line.quantity * line.rate_per_ltr if line.quantity and line.rate_per_ltr else 0.0


class MilkChemicalConsumptionLine(models.Model):
    _name = 'milk.chemical.consumption.line'
    _description = 'Milk Chemical Consumption Line'

    collection_id = fields.Many2one('milk.collection', string="Collection", ondelete='cascade')
    consumption_line_id = fields.Many2one('chemical.consumption.line', string="Consumption Line")
    name = fields.Char(string="Test Name")
    product_id = fields.Many2one('product.product', string="Product")
    uom_id = fields.Many2one('uom.uom', string="Unit of Measure", related='product_id.uom_id', store=True)
    quantity = fields.Float(string="Quantity", compute='_compute_quantity', store=True)

    @api.depends('collection_id.total_number_of_can', 'consumption_line_id.quantity')
    def _compute_quantity(self):
        for line in self:
            cans = line.collection_id.total_number_of_can or 0.0
            per_can = line.consumption_line_id.quantity or 0.0
            if cans and per_can:
                line.quantity = cans * per_can
            else:
                line.quantity = 0.0



class MilkVolumeChemicalConsumptionLine(models.Model):
    _name = 'milk.volume.chemical.consumption.line'
    _description = 'Milk Volume Chemical Consumption Line'

    collection_id = fields.Many2one('milk.collection', string="Collection", ondelete='cascade')
    consumption_line_id = fields.Many2one('volume.chemical.consumption', string="Consumption Line")
    name = fields.Char(string="Test Name")
    product_id = fields.Many2one('product.product', string="Product")
    uom_id = fields.Many2one('uom.uom', string="Unit of Measure", related='product_id.uom_id', store=True)
    quantity = fields.Float(string="Quantity")
