from odoo import models, fields


class FleetDriverDetailedReportWizard(models.TransientModel):
    _name = 'fleet.driver.detailed.report.wizard'
    _description = 'Fleet Driver Detailed Report Wizard'

    date_from = fields.Date(string="Start Date")
    date_to = fields.Date(string="End Date")

    def _get_default_driver(self):
        return self.vehicle_id.bdfp_driver_id

    vehicle_id = fields.Many2one('fleet.vehicle', string="Vehicle")
    driver_id = fields.Many2one(
        'hr.employee', string='Driver',
        domain=[('driver_designation', '=', 'driver'), ('driver_status', '=', 'available')],
        default=_get_default_driver
    )
    helper_id = fields.Many2one(
        'hr.employee', string='Helper',
        domain=[('driver_designation', '=', 'helper'), ('driver_status', '=', 'available')]
    )
    company_id = fields.Many2one(
        'res.company', string="Company",
        default=lambda self: self.env.company
    )

    def action_print_driver_xlsx(self):
        """Prepares trip data and passes it as raw data to the XLSX report action."""

        # Build the domain for filtering trips
        domain = ['|','&', ('driver_designation', '=', 'driver'),('driver_designation', '=', 'helper'),
                  ('is_driver_helper', '=', True), ('driver_status', '=', 'available')]
        # if self.date_from:
        #     domain.append(('starting_date', '>=', self.date_from))
        # if self.date_to:
        #     domain.append(('ending_date', '<=', self.date_to))

        if self.vehicle_id:
            domain.append(('driver_trip_ids.vehicle_id', 'in', [self.vehicle_id.id]))
        if self.driver_id:
            domain.append(('id', '=', self.driver_id.id))
        if self.company_id:
            domain.append(('company_id', '=', self.company_id.id))

        # Fetch relevant trips
        # trips = self.env['fleet.trip'].search(domain, order="driver_id, starting_date")
        trips = self.env['hr.employee'].search(domain, order="id")

        # Pass required info directly in `data` to avoid referencing deleted wizard records
        data = {
            # 'date_from': self.date_from.strftime('%Y-%m-%d') if self.date_from else '',
            # 'date_to': self.date_to.strftime('%Y-%m-%d') if self.date_to else '',
            'vehicle_id': self.vehicle_id.name if self.vehicle_id else '',
            'driver_id': self.driver_id.name if self.driver_id else '',
            'company_id': self.company_id.name if self.company_id else '',
            'trip_ids': trips.ids,
        }

        return self.env.ref('fleet_management.action_fleet_driver_detailed_report_xlsx').report_action(
            trips, data=data
        )
