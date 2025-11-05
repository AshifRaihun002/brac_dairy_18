from odoo import api, fields, models, _


class MilkRejection(models.Model):
    _name = 'milk.rejection'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Milk Rejection'
    _order = 'date desc'

    name = fields.Char(string='Milk Rejection Reference', required=True, default='New', readonly=True, copy=False)
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today, tracking=True)
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center", required=True, tracking=True,
                                         domain=[('is_chilling_center', '=', True)],
                                         default=lambda self: self.env.company.id)
    collection_point_id = fields.Many2one('stock.warehouse', string="Collection Point", tracking=True)
    area_id = fields.Many2one('area.area', string="Area", related='chilling_center_id.area_id', store=True)
    region_id = fields.Many2one('region.region', string="Region", related='area_id.region_id', store=True)
    shift = fields.Selection([('am', 'AM'), ('pm', 'PM')], string="Shift", tracking=True)
    fat = fields.Float(string="Fat (%)", tracking=True)
    clr = fields.Float(string="CLR (%)", tracking=True)
    quantity = fields.Float(string="Quantity", tracking=True)
    reason = fields.Selection([('adulteration', 'Adulteration'), ('temperature', 'Temperature'),
                               ('acidity', 'Acidity Low'), ('bad_smell', 'Bad Smell'),
                               ('soda', 'Soda (+Ve)'), ('formalin', 'Formalin (+Ve)'),
                               ('salt', 'Salt (+Ve)'), ('sugar', 'Sugar (+Ve)'),
                               ('hydrogen', 'Hydrogen Peroxide (+Ve)'), ('veg_fat', 'Vegetable Fat (+Ve)'),
                               ('starch', 'Starch (+Ve)'), ('urea', 'Urea (+Ve)'),
                               ('fat_below_standard', 'Fat Below Standard'), ('clr_below_standard', 'CLR Below Standard'),
                               ('alcohol', 'Alcohol (+Ve)'), ('cob', 'Cob (+Ve)'),
                               ('ph_not_standard', 'pH Not Standard'), ('others', 'Others')], string="Reason", tracking=True)
    producer_id = fields.Many2one('res.partner', string="Producer", tracking=True)
    producer_code = fields.Char(string="Producer Code", related='producer_id.producer_code', store=True)
    state = fields.Selection([('draft', 'Draft'), ('confirm', 'Confirm')], string="State", default='draft', tracking=True)

    def button_confirm(self):
        for rec in self:
            if rec.state == 'draft':
                rec.state = 'confirm'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                if vals.get('chilling_center_id'):
                    company = self.env['res.company'].sudo().browse(vals['chilling_center_id'])
                else:
                    company = self.env.company

                prefix = ''.join(word[0] for word in company.name.split() if word).upper()

                seq = self.env['ir.sequence'].next_by_code('milk.rejection') or '00000'

                vals['name'] = f"{prefix}-{seq}"

        return super(MilkRejection, self).create(vals_list)
