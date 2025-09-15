from odoo import models, fields


class FleetTripIncident(models.Model):
    _name = 'fleet.trip.incident'
    _description = 'Fleet Trip Incident'
    _order = 'date_time desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    trip_id = fields.Many2one('fleet.trip', string='Trip', required=True)
    name = fields.Char(string='Incident Title', required=True)
    date_time = fields.Datetime(string='Date & Time', required=True, default=fields.Datetime.now)
    location = fields.Char(string='Location', required=True)
    incident_type = fields.Selection([
        ('breakdown', 'Breakdown'),
        ('accident', 'Accident'),
        ('delay', 'Delay'),
        ('theft', 'Theft'),
        ('other', 'Other'),
    ], string='Incident Type', required=True)
    description = fields.Text(string='Description', required=True)
    action_taken = fields.Text(string='Action Taken')
    status = fields.Selection([
        ('open', 'Open'),
        ('in_progress', 'In Progress'),
        ('resolved', 'Resolved'),
        ('closed', 'Closed'),
    ], string='Status', default='open')
    resolved_by = fields.Many2one('res.users', string='Resolved By')
    resolved_date = fields.Datetime(string='Resolved Date')

    def action_resolve(self):
        self.write({
            'status': 'resolved',
            'resolved_by': self.env.user.id,
            'resolved_date': fields.Datetime.now()
        })

    def action_close(self):
        self.write({'status': 'closed'})