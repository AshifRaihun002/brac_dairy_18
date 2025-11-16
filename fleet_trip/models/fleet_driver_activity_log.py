# fleet_driver_activity_log.py

from odoo import models, fields, api,_
from datetime import date

from odoo.exceptions import UserError


class FleetDriverActivityLog(models.Model):
    _name = 'fleet.driver.activity.log'
    _description = 'Fleet Driver Activity Log'
    _order = 'activity_date desc'

    name = fields.Char(string='Reference', required=True, copy=False, readonly=True, default=lambda self: _('New'))

    driver_id = fields.Many2one('hr.employee', string='Driver', required=True, domain="[('is_driver_helper', '=', True),"
                                                                                      "('driver_designation', '=', 'driver')]")
    helper_id = fields.Many2one('hr.employee', string='Helper', domain="[('is_driver_helper', '=', True),"
                                                                       "('driver_designation', '=', 'helper')]")
    activity_date = fields.Date(string='Activity Date', default=fields.Date.context_today, required=True)
    activity_type = fields.Selection([
        ('trip', 'Trip'),
        ('maintenance', 'Maintenance'),
        ('training', 'Training'),
        ('standby', 'Standby'),
        ('off_duty', 'Off Duty'),
        ('other', 'Other'),
    ], string='Activity Type', required=True)
    activity_description = fields.Text(string='Activities / Description')
    issued_by = fields.Many2one('res.users', string='Issued By', default=lambda self: self.env.user)
    remarks = fields.Text(string='Remarks')

    pin = fields.Char(string='PIN', related='driver_id.identification_id', store=True)

    def print_activity_report(self):
        """Print the activity report."""
        self.ensure_one()
        report_action = self.env.ref('fleet_trip.action_report_driver_activity_xlsx')
        if not report_action:
            raise UserError(_('Report action not found. Please contact your administrator.'))
        
        return report_action.report_action(self)

    @api.model_create_multi
    def create(self, vals_list):
        for rec in vals_list:
            if rec.get('name', _("New")) == _("New"):
                rec['name'] = self.env['ir.sequence'].next_by_code('fleet.driver.activity.log') or _("New")

        return super(FleetDriverActivityLog, self).create(vals_list)