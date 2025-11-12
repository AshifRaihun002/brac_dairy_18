# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from datetime import datetime


class FuelReceiveReportWizard(models.TransientModel):
    _name = 'fuel.receive.report.wizard'
    _description = 'Fuel Receive Report Wizard'

    date_from = fields.Date(string='From Date', required=True, default=fields.Date.context_today)
    date_to = fields.Date(string='To Date', required=True, default=fields.Date.context_today)
    vehicle_ids = fields.Many2many('fleet.vehicle', string='Vehicles')
    driver_ids = fields.Many2many('hr.employee', string='Drivers')
    fuel_type = fields.Selection([
        ('diesel', 'Diesel'),
        ('gasoline', 'Gasoline'),
        ('electric', 'Electric'),
        ('hybrid', 'Hybrid'),
        ('cng', 'CNG'),
    ], string='Fuel Type')

    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    printer_user_id = fields.Many2one('res.users', string='Printed By', default=lambda self: self.env.user)

    # ------------------------------------------------------------
    # Data Builder
    # ------------------------------------------------------------
    def get_detailed_report_data(self):
        date_from = datetime.combine(self.date_from, datetime.min.time())
        date_to = datetime.combine(self.date_to, datetime.max.time())

        domain = [
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to),
        ]

        if self.vehicle_ids:
            domain.append(('vehicle_id', 'in', self.vehicle_ids.ids))
        if self.driver_ids:
            domain.append(('driver_id', 'in', self.driver_ids.ids))
        if self.fuel_type:
            domain.append(('vehicle_id.fuel_type', '=', self.fuel_type))

        # Main data source
        fuel_consumptions = self.env['fuel.consumption'].sudo().search(domain)

        report_data = []
        for consumption in fuel_consumptions:
            vehicle = consumption.vehicle_id
            driver = consumption.driver_id

            fuel_logs = []
            for line in consumption.fuel_consumption_lines:
                total_amount = (line.credit_fuel_taken or 0.0) + (line.cash_fuel_taken or 0.0)
                fuel_logs.append({
                    'date': line.create_date.date(),
                    'pump_location': line.fuel_pump_location or 'N/A',
                    'consumption_type': line.consumption_type or '',
                    'fuel_type': vehicle.fuel_type or self.fuel_type or 'Diesel',
                    'credit_fuel': line.credit_fuel_taken or 0.0,
                    'cash_fuel': line.cash_fuel_taken or 0.0,
                    'total_amount': total_amount,
                })

            report_data.append({
                'vehicle_name': vehicle.license_plate or vehicle.name or 'N/A',
                'driver_name': driver.name if driver else 'N/A',
                'pin': driver.pin or 'N/A',
                'fuel_type': vehicle.fuel_type or 'Diesel',
                'fuel_logs': fuel_logs,
                'total_qty': sum(line['total_amount'] for line in fuel_logs),
            })

        return {
            'company_name': self.company_id.name,
            'report_data': report_data,
            'printed_by': self.printer_user_id.name,
            'date_from': self.date_from,
            'date_to': self.date_to,
        }

    # ------------------------------------------------------------
    # Preview Actions
    # ------------------------------------------------------------
    # def preview_pdf_report(self):
    #     """Open preview of report in HTML format (browser view)."""
    #     self.ensure_one()
    #     report = self.env.ref('fleet_incident.action_fuel_receive_report')
    #     # Return action to open report in browser (HTML preview)
    #     return {
    #         'type': 'ir.actions.report',
    #         'report_name': report.report_name,
    #         'report_type': 'qweb-html',
    #         'report_file': report.report_file,
    #         'context': dict(self.env.context),
    #         'data': {'ids': self.ids},
    #     }

    # ------------------------------------------------------------
    # Report Actions
    # ------------------------------------------------------------
    def action_generate_fuel_receive_report(self):
        """Download PDF directly (force download)."""
        self.ensure_one()
        report = self.env.ref('fleet_incident.action_fuel_receive_report')
        # Return action to download PDF file
        return report.report_action(self)