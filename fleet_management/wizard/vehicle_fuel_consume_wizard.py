from odoo import models, fields, api, _
from odoo.exceptions import UserError

class FleetVehicleReportWizard(models.TransientModel):
    _name = "vehicle.consume.balance.report.wizard"
    _description = "Fleet Vehicle Fuel Consumption & Balance Report"
    date_from = fields.Date(string="From", required=True)
    date_to = fields.Date(string="To", required=True)
    driver_id = fields.Many2one('hr.employee', string="Driver")
    vehicle_id = fields.Many2one('fleet.vehicle', string="Vehicle")

    def action_download_fuel_consumption_xlsx(self):
        self.ensure_one()
        return self.env.ref('fleet_management.action_fleet_vehicle_report_xlsx').report_action(self, data={
            'wizard_id': self.id,
            'fuel_consumptions': self.get_fuel_consumption_data().ids,
            'date_from': self.date_from,
            'date_to': self.date_to
        })
        
    def action_download_driver_consumption_xlsx(self):
        self.ensure_one()
        return self.env.ref('fleet_management.action_fleet_driver_report_xlsx').report_action(self, data={
            'wizard_id': self.id,
            'fuel_consumptions': self.get_fuel_consumption_data().ids,
            'date_from': self.date_from,
            'date_to': self.date_to
        })
    def get_fuel_consumption_data(self):
        """
        Get fuel consumption data from fleet_trip models
        """
        domain = []
        if self.date_from:
            domain.append(('create_date', '>=', self.date_from))
        if self.date_to:
            domain.append(('create_date', '<=', self.date_to))
        if self.driver_id:
            domain.append(('driver_id', '=', self.driver_id.id))
        if self.vehicle_id:
            domain.append(('vehicle_id', '=', self.vehicle_id.id))
        
        fuel_consumptions = self.env['fuel.consumption'].search(domain)
        return fuel_consumptions

