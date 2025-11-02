from odoo import models, fields, api, _
from odoo.exceptions import UserError

class FleetVehicleReportWizard(models.TransientModel):
    _name = "vehicle.consume.balance.report.wizard"
    _description = "Fleet Vehicle Fuel Consumption & Balance Report"

    date_from = fields.Date(string="From Date", required=True)
    date_to = fields.Date(string="To Date", required=True)

    driver_ids = fields.Many2many(
        'hr.employee',
        string="Drivers",
        help="Select one or more drivers. Leave empty to include all."
    )

    vehicle_ids = fields.Many2many(
        'fleet.vehicle',
        string="Vehicles",
        help="Select one or more vehicles. Leave empty to include all."
    )

    # -------------------------------------------------------------------------
    # MAIN ACTION: VEHICLE-WISE XLSX REPORT
    # -------------------------------------------------------------------------
    def action_download_fuel_consumption_xlsx(self):
        """Generate Vehicle-Wise Fuel Consumption XLSX report."""
        self.ensure_one()
        fuel_records = self.get_fuel_consumption_data()
        return self.env.ref('fleet_management.action_fleet_vehicle_report_xlsx').report_action(
            self,
            data={
                'wizard_id': self.id,
                'fuel_consumptions': fuel_records.ids,
                'date_from': self.date_from.strftime('%Y-%m-%d') if self.date_from else '',
                'date_to': self.date_to.strftime('%Y-%m-%d') if self.date_to else '',
            }
        )

    # -------------------------------------------------------------------------
    # SECOND ACTION: DRIVER-WISE XLSX REPORT
    # -------------------------------------------------------------------------
    def action_download_driver_consumption_xlsx(self):
        """Generate Driver-Wise Fuel Consumption XLSX report."""
        self.ensure_one()
        fuel_records = self.get_fuel_consumption_data()
        return self.env.ref('fleet_management.action_fleet_driver_report_xlsx').report_action(
            self,
            data={
                'wizard_id': self.id,
                'fuel_consumptions': fuel_records.ids,
                'date_from': self.date_from.strftime('%Y-%m-%d') if self.date_from else '',
                'date_to': self.date_to.strftime('%Y-%m-%d') if self.date_to else '',
            }
        )

    # -------------------------------------------------------------------------
    # FETCH wise DATA LOGIC
    # -------------------------------------------------------------------------
    def get_fuel_consumption_data(self):
        """Get fuel consumption data filtered by driver(s), vehicle(s), and date range."""
        domain = []

        if self.date_from:
            domain.append(('create_date', '>=', self.date_from))
        if self.date_to:
            domain.append(('create_date', '<=', self.date_to))
        if self.driver_ids:
            domain.append(('driver_id', 'in', self.driver_ids.ids))
        if self.vehicle_ids:
            domain.append(('vehicle_id', 'in', self.vehicle_ids.ids))

        fuel_consumptions = self.env['fuel.consumption'].search(domain, order='create_date asc')

        # Allow showing all if no filters are given
        if not fuel_consumptions and not (self.driver_ids or self.vehicle_ids):
            fuel_consumptions = self.env['fuel.consumption'].search([], order='create_date asc')

        if not fuel_consumptions:
            raise UserError(_("No fuel consumption records found for the selected criteria."))

        return fuel_consumptions
