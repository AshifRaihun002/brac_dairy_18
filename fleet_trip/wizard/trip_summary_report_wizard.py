# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from datetime import datetime

class FleetTripAllowanceWizard(models.TransientModel):
    _name = "fleet.trip.allowance.wizard"
    _description = "Fleet Trip Allowance Report Wizard"

    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True
    )
    driver_ids = fields.Many2many(
        'hr.employee',
        string='Drivers',
        tracking=True,
        domain=[('is_driver_helper', '=', True), ('driver_status', '=', 'available')],
        required=True
    )

    def get_detailed_report_data(self):
        report_data = []
        date_start = datetime.combine(self.date_from, datetime.min.time())
        date_end = datetime.combine(self.date_to, datetime.max.time())

        drivers = self.env['hr.employee'].sudo().search([
            ('id', 'in', self.driver_ids.ids)
        ])

        for driver in drivers:
            trips = self.env['fleet.trip'].sudo().search([
                ('driver_id', '=', driver.id),
                ('starting_date', '>=', date_start),
                ('ending_date', '<=', date_end),
                ('company_id', '=', self.company_id.id),
            ])
            # ('state', '=', 'done'),

            total_allowance = sum(trips.mapped('driver_id.total_compensation_earned'))
            get_param = self.env['ir.config_parameter'].sudo().get_param
            driver_rate = float(get_param('fleet_trip.driver_per_km_compensation', 0.0))
            report_data.append({
                'pin': driver.pin,
                'driver_id': driver.id,
                'driver_name': driver.name,
                # 'employee_id': driver.employee_id,
                'trip_count': len(trips),
                # 'distance_covered': sum((driver.driver_trip_ids | driver.helper_trip_ids).mapped('distance_covered')),
                'distance_covered':sum(trips.mapped('distance_covered')),
                'total_allowance': sum(trips.mapped('distance_covered'))*driver_rate,
                # 'total_allowance': driver.total_compensation_earned or 0,
                'company': driver.company_id.name,
            })

        return {'report_data': report_data}

    def action_print_xlsx(self):
        report = self.env.ref('fleet_trip.report_fleet_trip_allowance_xlsx_action')
        data = self.get_detailed_report_data()
        action = report.report_action(self, data=data)
        action.update({'close_on_report_download': True})
        return action
