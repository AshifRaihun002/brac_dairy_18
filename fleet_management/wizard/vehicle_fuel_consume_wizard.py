from odoo import models, fields, api, _
from odoo.exceptions import UserError

class FleetVehicleReportWizard(models.TransientModel):
    _name = "vehicle.consume.balance.report.wizard"
    _description = "Fleet Vehicle Fuel Consumption & Balance Report"

    date_from = fields.Date(string="From", required=True)
    date_to = fields.Date(string="To", required=True)
    driver_id = fields.Many2one('hr.employee', string="Driver")
    vehicle_id = fields.Many2one('fleet.vehicle', string="Vehicle")

    def _get_fuel_model(self):
        if 'fleet.vehicle.log' in self.env:
            return self.env['fleet.vehicle.log']

        if 'fleet.vehicle.log' in self.env:
            return self.env['fleet.vehicle.log']
        raise UserError(_("No fuel log model found. Please confirm model 'fleet.vehicle.log' exists."))

    def action_download_fuel_consumption_xlsx(self):
        self.ensure_one()
        return self.env.ref('fleet_management.action_fleet_vehicle_report_xlsx').report_action(self, data={
            'wizard_id': self.id,
        })
