from datetime import datetime
from odoo import models, fields, api, _


class IndentProcess(models.Model):
    _name = 'indent.process'
    _description = 'Indent Process'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Indent Number', copy=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, tracking=True)
    state = fields.Selection([('draft', 'Draft'), ('approved', 'Approved'), ('cancel', 'Cancel')], string='Status', default='draft', tracking=True)
    requesting_user_id = fields.Many2one('hr.employee', string='Requisitioner', default=lambda self: self.env.user.employee_id, tracking=True)
    requesting_department_id = fields.Many2one('hr.department', string='Requesting Department', tracking=True)
    indent_date = fields.Date(string='Indent Date', default=fields.Datetime.now, tracking=True)
    location_id = fields.Many2one('stock.location', string='Location', tracking=True)
    indent_ref = fields.Char(string='Indent Reference', tracking=True)
    indent_line_ids = fields.One2many('indent.line', 'indent_id', string='Indent Lines', tracking=True)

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
    quantity = fields.Float(string='Quantity', tracking=True)
    product_uom = fields.Many2one('uom.uom', string='Unit', tracking=True)
    unit_price = fields.Float(string='Avg Unit Price', compute='_compute_unit_price', tracking=True)
    available_quantity = fields.Float(string='Available Quantity', tracking=True)
    remarks = fields.Text(string='Remarks', tracking=True)

    @api.depends('product_id')
    def _compute_available_quantity(self):
        for record in self:
            record.unit_price = record.product_id.lst_price

