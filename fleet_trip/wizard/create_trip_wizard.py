from odoo import models, fields, api, _
from odoo.exceptions import UserError

class CreateTripLines(models.TransientModel):
    _name = 'create.trip.lines'
    _description = 'Wizard to Create Multiple Trips from Requisitions'

    create_trips_wizard_id = fields.Many2one('create.trips.wizard', string='Wizard')
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle')
    driver_id = fields.Many2one('hr.employee', string='Driver',domain=[('is_driver_helper', '=', True), ('driver_designation', '=', 'driver'),
                                        ('driver_status', '=', 'available')])
    helper_id = fields.Many2one('hr.employee', string='Helper',domain=[('is_driver_helper', '=', True), ('driver_designation', '=', 'helper'),
                                        ('driver_status', '=', 'available')])



class CreateTripsWizard(models.TransientModel):
    _name = 'create.trips.wizard'
    _description = 'Wizard to Create Multiple Trips from Requisitions'

    requisition_ids = fields.Many2many('milk.tanker.requisition', string='Requisitions')
    trip_lines_ids = fields.One2many('create.trip.lines', 'create_trips_wizard_id', string='Trip Lines')

    def action_create_trips(self):
        for wizard in self:
            trips=[]
            for req in wizard.requisition_ids:
                if req.state != 'approved':
                    raise UserError(_("Requisition %s is not in 'Approved' state.") % req.name)
                req.allowed_trip_ids = [(5,0,0)]

            for trip_line in wizard.trip_lines_ids:
                trip = self.env['fleet.trip'].create({
                    'vehicle_id': trip_line.vehicle_id.id,
                    'driver_id': trip_line.driver_id.id,
                    'helper_id': trip_line.helper_id.id,
                })
                for requisition in wizard.requisition_ids:
                    requisition.allowed_trip_ids = [(4, trip.id)]
                # trip_line.write({'trip_id': trip.id})
                trips.append(trip.id)
            action = self.env['ir.actions.act_window']._for_xml_id('fleet_trip.action_fleet_trip')

            if len(trips) == 1:
                action.update({
                    'view_mode': 'form',
                    'res_id': trips[0],
                    'views': [(False, 'form')],
                })
            else:
                action.update({
                    'view_mode': 'list,form',
                    'domain': [('id', 'in', trips)],
                })
            return action
