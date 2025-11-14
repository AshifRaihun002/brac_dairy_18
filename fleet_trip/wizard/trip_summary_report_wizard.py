# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from datetime import datetime

from odoo.exceptions import UserError


class FleetTripAllowanceWizard(models.TransientModel):
    _name = "fleet.trip.allowance.wizard"
    _description = "Fleet Trip Allowance Report Wizard"

    # -------------------------
    # BASIC FIELDS
    # -------------------------
    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True
    )

    # -------------------------
    # DRIVER-WISE REPORT
    # -------------------------
    driver_ids = fields.Many2many(
        'hr.employee',
        'fleet_trip_allowance_wizard_driver_rel',
        'wizard_id', 'employee_id',
        string='Drivers',
        domain=lambda self: [
            ('is_driver_helper', '=', True),
            ('driver_status', '=', 'available'),
            ('driver_designation', '=', 'driver'),
            ('company_id', '=', self.env.company.id),
        ],
        required=False,
    )

    # Trip Summary Preparation: Driver Wise Trip Allowance Preparing Report Data:
    def get_detailed_report_data(self):
        """Fetch driver-wise trip allowance data"""
        report_data = []
        date_start = datetime.combine(self.date_from, datetime.min.time())
        date_end = datetime.combine(self.date_to, datetime.max.time())

        if not self.driver_ids:
            drivers = self.env['hr.employee'].sudo().search([
                ('is_driver_helper', '=', True),
                ('driver_status', '=', 'available'),
                ('driver_designation', '=', 'driver'),
                ('company_id', '=', self.company_id.id),
            ])
        else:
            drivers = self.driver_ids

        # get_param = self.env['ir.config_parameter'].sudo().get_param
        # driver_rate = float(get_param('fleet_trip.driver_per_km_compensation', 0.0))

        for driver in drivers:
            trips = self.env['fleet.trip'].sudo().search([
                ('driver_id', '=', driver.id),
                ('trip_start_time', '>=', date_start),
                ('trip_end_time', '<=', date_end),
                ('company_id', '=', self.company_id.id),
            ])
            if not trips:
                continue

            total_distance = 0.0
            total_allowance = 0.0

            # total_distance = sum(trips.mapped('distance_covered'))
            # total_allowance = total_distance * driver_rate

            for trip in trips:
                allowance_lines = trip.allowance_id.line_ids
                if not allowance_lines:
                    continue  # skip if no allowance lines set for this trip

                this_line = allowance_lines.filtered(
                    lambda x: x.distance_from <= trip.distance_covered <= x.distance_to
                )
                if not this_line:
                    continue

                total_distance += trip.distance_covered or 0.0
                total_allowance += (this_line.driver_allowance_per_km or 0.0) * (trip.distance_covered or 0.0)

            if total_distance == 0.0:
                continue


            report_data.append({
                'pin': driver.pin,
                'driver_id': driver.id,
                'driver_name': driver.name,
                'trip_count': len(trips),
                'distance_covered': total_distance,
                'total_allowance': total_allowance,
                'company': driver.company_id.name,
            })

        return {'report_data': report_data}

    # Trip Summary : Driver Wise Trip Allowance Summary XLSX print action:
    def action_print_xlsx(self):
        report = self.env.ref('fleet_trip.report_fleet_trip_allowance_xlsx_action')
        data = self.get_detailed_report_data()
        action = report.report_action(self, data=data)
        action.update({'close_on_report_download': True})
        return action

    # -------------------------
    # HELPER-WISE REPORT
    # -------------------------
    helper_ids = fields.Many2many(
        'hr.employee',
        'fleet_trip_allowance_wizard_helper_rel',
        'wizard_id', 'employee_id',
        string='Helpers',
        domain=[
            ('is_driver_helper', '=', True),
            ('driver_status', '=', 'available'),
            ('driver_designation', '=', 'helper'),
        ],
        required=False,
    )

    # driver wise trip allowance report download action:
    def action_driver_wise_xlsx_report(self):
        """Driver-wise Trip Allowance XLSX print action"""
        self.ensure_one()
        report = self.env.ref('fleet_trip.action_report_trip_allowance_xlsx')
        data = {
            'date_from': self.date_from.strftime('%Y-%m-%d'),
            'date_to': self.date_to.strftime('%Y-%m-%d'),
            'driver_ids': self.driver_ids.ids,
        }

        # Pass the wizard record itself, not driver_ids
        action = report.report_action(self, data=data)
        action.update({'close_on_report_download': True})
        return action



    # Helper Wise Trip Allowance Preparing Report Data:
    def get_helper_report_data(self):
        """Fetch helper-wise trip allowance data"""
        report_data = []
        date_start = datetime.combine(self.date_from, datetime.min.time())
        date_end = datetime.combine(self.date_to, datetime.max.time())

        if not self.helper_ids:
            helpers = self.env['hr.employee'].sudo().search([
                ('is_driver_helper', '=', True),
                ('driver_status', '=', 'available'),
                ('driver_designation', '=', 'helper'),
                ('company_id', '=', self.company_id.id),
            ])
        else:
            helpers = self.helper_ids

        # get_param = self.env['ir.config_parameter'].sudo().get_param
        # helper_rate = float(get_param('fleet_trip.helper_per_km_compensation', 0.0))

        for helper in helpers:
            trips = self.env['fleet.trip'].sudo().search([
                ('helper_id', '=', helper.id),
                ('trip_start_time', '>=', date_start),
                ('trip_end_time', '<=', date_end),
                ('company_id', '=', self.company_id.id),
            ])

            if not trips:
                continue

            total_trips = len(trips)
            total_distance = 0.0
            total_allowance = 0.0

            for trip in trips:
                allowance_lines = trip.allowance_id.line_ids
                if not allowance_lines:
                    continue

                this_line = allowance_lines.filtered(
                    lambda x: x.distance_from <= trip.distance_covered <= x.distance_to
                )
                if not this_line:
                    continue

                total_distance += trip.distance_covered or 0.0
                total_allowance += (this_line.helper_allowance_per_km or 0.0) * (trip.distance_covered or 0.0)

            total_locations = " - ".join(trips.chilling_center_ids.mapped('name')) if trips.chilling_center_ids else ''

            # total_allowance = total_trips * helper_rate
            # total_distance = sum(trips.mapped('distance_covered'))


            report_data.append({
                'pin': helper.pin,
                'helper_id': helper.id,
                'helper_name': helper.name,
                'trip_count': total_trips,
                'total_allowance': total_allowance,
                'total_locations': total_locations,
                'total_distance': total_distance,
                'company': helper.company_id.name,
            })

        return {'report_data': report_data}

    def action_print_helper_xlsx(self):
        """Helper-wise XLSX print action"""
        report = self.env.ref('fleet_trip.report_helper_trip_allowance_xlsx_action')
        data = self.get_helper_report_data()
        action = report.report_action(self, data=data)
        action.update({'close_on_report_download': True})
        return action
