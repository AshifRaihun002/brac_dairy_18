from odoo import models, fields, api

class TransportRequisition(models.Model):
    _name = 'transport.requisition'
    _description = 'Transport Requisition'
    _order = 'requested_date desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Requisition Number', required=True, readonly=True, default='New')
    chilling_center_id = fields.Many2one('res.company', string='Chilling Center', required=True,
                                         domain=[('is_chilling_center', '=', True)])
    required_capacity = fields.Float(string='Required Capacity (Ltr)', required=True)
    requested_date = fields.Date(string='Requested Date', required=True, default=fields.Date.today)
    from_date = fields.Date(string='From Date', required=True)
    thru_date = fields.Date(string='Thru Date', required=True)
    route_name = fields.Many2one('fleet.route', string='Route Name', readonly=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('allocated', 'Allocated'),
        ('done', 'Done'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', readonly=True)

    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            vals['name'] = self.env['ir.sequence'].next_by_code('transport.requisition') or 'New'
        return super(TransportRequisition, self).create(vals)

    def action_submit(self):
        self.write({'state': 'submitted'})

    def action_approve(self):
        self.write({'state': 'approved'})

    def action_allocate(self):
        self.write({'state': 'allocated'})

    def action_done(self):
        self.write({'state': 'done'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})