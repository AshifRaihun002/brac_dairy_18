from odoo import api, fields, models, _
from odoo.exceptions import UserError


class MilkCollection(models.Model):
    _name = 'milk.collection'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Milk Collection'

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

    def button_confirm(self):
        pass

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


class MilkCollectionLine(models.Model):
    _name = 'milk.collection.line'
    _description = 'Milk Collection Line'

    milk_collection_id = fields.Many2one('milk.collection', string="Milk Collection", ondelete='cascade')
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center",
                                         related='milk_collection_id.chilling_center_id', store=True)
    partner_id = fields.Many2one('res.partner', string="Producer", required=True)
    product_id = fields.Many2one('product.product', string="Product", required=True)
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
