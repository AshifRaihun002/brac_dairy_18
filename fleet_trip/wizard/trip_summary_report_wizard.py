# -*- coding: utf-8 -*-
from odoo import api, fields, models
from datetime import datetime

class FleetTripAllowanceWizard(models.TransientModel):
    _name = "fleet.trip.allowance.wizard"
    _description = "Fleet Trip Allowance Report Wizard"

    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    driver_ids = fields.Many2many('hr.employee', string='Driver',  tracking=True,
                                domain=[('is_driver', '=', True), ('driver_status', '=', 'available')])

    def _build_context(self):
        return {
            'date_from': self.date_from,
            'date_to': self.date_to,
            'company_id': self.company_id.id,
            'driver_ids': self.driver_ids.ids,
        }

    # def action_print_xlsx(self):
    #     data = {'form': self._build_context()}
    #     return self.env.ref('fleet_trip.report_fleet_trip_allowance_xlsx_action').report_action(self, data=data)
