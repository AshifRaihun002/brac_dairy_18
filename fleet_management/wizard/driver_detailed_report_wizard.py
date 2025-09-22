from odoo import models, fields


class FleetDriverDetailedReportWizard(models.TransientModel):
    _name = 'fleet.driver.detailed.report.wizard'
    _description = 'Fleet Driver Detailed Report Wizard'

    date_from = fields.Date(string="Start Date")
    date_to = fields.Date(string="End Date")
    # vehicle_id = fields.Many2one('fleet.vehicle', string="Vehicle")
    driver_id = fields.Many2one('res.partner', string="Driver")

    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)

    def _build_context(self):
        return {
            'date_from': self.date_from,
            'date_to': self.date_to,
            #         'vehicle_id': self.vehicle_id.id if self.vehicle_id else False,
            #         'driver_id': self.driver_id.id if self.driver_id else False,
            # 'company_id': self.company_id.id if self.company_id else False,
        }

    def action_print_driver_xlsx(self):
        #     """Build domain dynamically based on filters. If driver_id is empty, fetch all drivers' trips."""
        domain = []
        if self.date_from:
            domain.append(('starting_date', '>=', self.date_from))
        if self.date_to:
            domain.append(('ending_date', '<=', self.date_to))
        #     if self.vehicle_id:
        #         domain.append(('vehicle_id', '=', self.vehicle_id.id))
        if self.driver_id:
            domain.append(('driver_id', '=', self.driver_id.id))
        #     if self.company_id:
        #         domain.append(('company_id', '=', self.company_id.id))
        #
        #     # If no driver selected, domain will return ALL drivers' trips
        trips = self.env['fleet.trip'].search(domain, order="driver_id, starting_date")

        data = {'form': self._build_context()}
        return self.env.ref('fleet_management.action_fleet_driver_detailed_report_xlsx').report_action(
            trips, data=data
        )
