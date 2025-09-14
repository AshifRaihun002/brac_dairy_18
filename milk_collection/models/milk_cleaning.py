from odoo import api, fields, models, _
from odoo.exceptions import UserError
from datetime import datetime


class MilkCleaning(models.Model):
    _name = 'milk.cleaning'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Milk Cleaning'
    _order = 'date desc'

    name = fields.Char(string='Milk Cleaning Reference', readonly=True, copy=False, required=True, default='New')
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today, tracking=True)
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center", required=True, tracking=True,
                                         domain="[('is_chilling_center', '=', True)]", default=lambda self: self.env.company.id)
    cip_start_time = fields.Datetime(string="CIP Start Time", tracking=True)
    seventy_five_hot_water = fields.Boolean(string="75c Hot Water", tracking=True, default=True)
    three_su_one_twenty = fields.Boolean(string="3% SU-120", tracking=True, default=True)
    seventy_eighty_hot_water = fields.Boolean(string="70-80c Hot Water", tracking=True, default=True)
    normal_water = fields.Boolean(string="Normal Water (10-20)", tracking=True, default=True)
    cip_end_time = fields.Datetime(string="CIP End Time", tracking=True)
    total_time = fields.Float(string="Total Time (Hour)", compute='_compute_total_time', store=True)
    worker_health = fields.Boolean(string="Worker Health", tracking=True, default=True)
    dress = fields.Boolean(string="Dress", tracking=True, default=True)
    nail = fields.Boolean(string="Nail", tracking=True, default=True)
    hair = fields.Boolean(string="Hair", tracking=True, default=True)
    appron = fields.Boolean(string="Appron", tracking=True, default=True)
    hair_cap = fields.Boolean(string="Hair Cap", tracking=True, default=True)
    mask = fields.Boolean(string="Mask", tracking=True, default=True)
    gamboot = fields.Boolean(string="Gamboot", tracking=True, default=True)
    lacto_meter = fields.Boolean(string="Lacto Meter", tracking=True, default=True)
    cylinder = fields.Boolean(string="Cylinder", tracking=True, default=True)
    pipette = fields.Boolean(string="Pipette", tracking=True, default=True)
    test_tube = fields.Boolean(string="Test Tube", tracking=True, default=True)
    test_tube_rack = fields.Boolean(string="Test Tube Rack", tracking=True, default=True)
    beutaro_meter = fields.Boolean(string="Beutaro Meter", tracking=True, default=True)
    beutaro_meter_rack = fields.Boolean(string="Beutaro Meter Rack", tracking=True, default=True)
    lab_table = fields.Boolean(string="Lab Table", tracking=True, default=True)
    milk_can = fields.Boolean(string="Milk Can", tracking=True, default=True)
    chakni_kapor = fields.Boolean(string="Chakni Kapor", tracking=True, default=True)
    milk_receive_tank = fields.Boolean(string="Milk Receive Tank", tracking=True, default=True)
    delivery_pipe = fields.Boolean(string="Delivery Pipe", tracking=True, default=True)
    delivery_pipe_mukh = fields.Boolean(string="Delivery Pipe Mukh", tracking=True, default=True)
    generator = fields.Boolean(string="Generator", tracking=True, default=True)
    cetrifuse_machine = fields.Boolean(string="Cetrifuse Machine", tracking=True, default=True)
    other_equipment = fields.Boolean(string="Other Equipment", tracking=True, default=True)
    lab_assiatant = fields.Char(string="Lab Assistant", tracking=True)
    in_charge = fields.Char(string="In Charge", tracking=True)
    remark = fields.Text(string="Remark", tracking=True)
    state = fields.Selection([('draft', 'Draft'), ('submit', 'Submitted')], string="State", default='draft',
                             tracking=True)

    def button_submit(self):
        for rec in self:
            if rec.state == 'draft':
                rec.state = 'submit'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                if vals.get('chilling_center_id'):
                    company = self.env['res.company'].sudo().browse(vals['chilling_center_id'])
                else:
                    company = self.env.company

                prefix = ''.join(word[0] for word in company.name.split() if word).upper()

                seq = self.env['ir.sequence'].next_by_code('milk.cleaning') or '00000'

                vals['name'] = f"{prefix}-{seq}"

        return super(MilkCleaning, self).create(vals_list)

    @api.depends('cip_start_time', 'cip_end_time')
    def _compute_total_time(self):
        for rec in self:
            if rec.cip_start_time and rec.cip_end_time:
                delta = rec.cip_end_time - rec.cip_start_time
                rec.total_time = delta.total_seconds() / 3600
            else:
                rec.total_time = 0.0

    def unlink(self):
        for rec in self:
            if rec.state == 'submit':
                raise UserError(_('You can not delete any submitted record!'))

        return super(MilkCleaning, self).unlink()
