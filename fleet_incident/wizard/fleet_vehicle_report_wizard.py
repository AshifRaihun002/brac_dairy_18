from odoo import models, fields, api, _
from odoo.exceptions import UserError

class FleetVehicleReportWizard(models.TransientModel):
    _name = "fleet.vehicle.report.wizard"
    _description = "Fleet Vehicle Report Wizard"

    operating_unit_id = fields.Many2one(
        "operating.unit", string="Operating Unit"
    )
    vehicle_group_id = fields.Many2one(
        "fleet.vehicle.group", string="Vehicle Group"
    )
    include_all = fields.Boolean(string="Include All Vehicles", default=True)

    def action_print_xlsx(self):
        domain = []
        if not self.include_all:
            if self.operating_unit_id:
                domain.append(("operating_unit_id", "=", self.operating_unit_id.id))
            if self.vehicle_group_id:
                domain.append(("vehicle_group_id", "=", self.vehicle_group_id.id))

        vehicles = self.env["fleet.vehicle"].search(domain)
        if not vehicles:
            raise UserError(_("No vehicles found for the selected criteria."))

        return self.env.ref("fleet_incident.report_fleet_vehicle_xlsx_action").report_action(
            self, data={"vehicle_ids": vehicles.ids}
        )

