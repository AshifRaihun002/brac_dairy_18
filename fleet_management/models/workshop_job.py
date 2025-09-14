from odoo import models, fields


class FleetWorkshopJob(models.Model):
    _name = 'fleet.workshop.job'
    _description = 'Fleet Workshop Job'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    requisition_id = fields.Many2one('fleet.workshop.requisition', string='Requisition', required=True)
    name = fields.Char(string='Job Description', required=True)
    mechanic_id = fields.Many2one('hr.employee', string='Mechanic', domain="[('job_id', '=', 'mechanic')]")
    start_date = fields.Datetime(string='Start Date')
    end_date = fields.Datetime(string='End Date')
    state = fields.Selection([
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('done', 'Done'),
    ], string='Status', default='pending')
    notes = fields.Text(string='Notes')

    def action_start(self):
        self.write({'state': 'in_progress', 'start_date': fields.Datetime.now()})

    def action_done(self):
        self.write({'state': 'done', 'end_date': fields.Datetime.now()})