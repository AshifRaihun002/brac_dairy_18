from odoo import models, fields, api


class FleetWorkshopRequisition(models.Model):
    _name = 'fleet.workshop.requisition'
    _description = 'Fleet Workshop Requisition'
    _order = 'date desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Requisition Number', required=True, readonly=True, default='New')
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle', required=True)
    date = fields.Date(string='Date', required=True, default=fields.Date.today)
    requested_by = fields.Many2one('res.users', string='Requested By', required=True,
                                   default=lambda self: self.env.user)
    description = fields.Text(string='Description', required=True)
    priority = fields.Selection([
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
    ], string='Priority', default='medium')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('in_progress', 'In Progress'),
        ('done', 'Done'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', readonly=True)

    job_ids = fields.One2many('fleet.workshop.job', 'requisition_id', string='Jobs')

    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            vals['name'] = self.env['ir.sequence'].next_by_code('fleet.workshop.requisition') or 'New'
        return super(FleetWorkshopRequisition, self).create(vals)

    def action_submit(self):
        self.write({'state': 'submitted'})

    def action_approve(self):
        self.write({'state': 'approved'})

    def action_start(self):
        self.write({'state': 'in_progress'})
        # 更新车辆状态
        if self.vehicle_id:
            self.vehicle_id.write({'state': 'maintenance'})

    def action_done(self):
        self.write({'state': 'done'})
        # 更新车辆状态
        if self.vehicle_id:
            self.vehicle_id.write({'state': 'available'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})