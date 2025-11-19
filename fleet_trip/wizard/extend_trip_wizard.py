# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class FleetTripExtendWizard(models.TransientModel):
    _name = 'fleet.trip.extend.wizard'
    _description = 'Wizard to Extend a Fleet Trip'

    trip_id = fields.Many2one(
        'fleet.trip',
        string="Trip",
        readonly=True,
        help="The current trip being extended."
    )
    requisition_ids = fields.Many2many(
        'milk.tanker.requisition',
        string='New Requisitions',
        required=True,
        domain=[('state', '=', 'approved')],
        help="Select new requisitions to add to the trip."
    )

    def action_extend_trip(self):
        """
        Adds the selected requisitions to the trip and logs a note.
        """
        self.ensure_one()
        if self.trip_id and self.requisition_ids:
            for req in self.requisition_ids:
                req.write({'state': 'trip_created'})
                req.allowed_trip_ids = [(4, self.trip_id.id)]
                self.trip_id.write({'related_requisition_ids': [(4, req.id)]})

            # trip_lines_vals = [(0,0, {'requisition_id': req_id.id}) for req_id in self.requisition_ids]
            # for line in self.requisition_ids:
            #     line.write({'state': 'trip_confirmed'})
            #     line.allowed_trip_ids = [(4, self.trip_id.id)]
            # current_state = self.trip_id.state
            # self.trip_id.write({ 'trip_requisition_ids': trip_lines_vals})
            # self.trip_id.trip_stops =[(5,0,0)]
            # self.trip_id.action_confirm(from_extend=True)
            # self.trip_id.write({'state': current_state})
            #
            # for req in self.requisition_ids:
            #     req.write({'trip_id': self.trip_id.id})
            # # The (4, req_id) command adds an existing record to a Many2many field
            # for req in self.requisition_ids:
            #     self.trip_id.write({'requisition_ids': [(4, req.id)]})
            #
            # # Log a note in the trip's chatter
            self.trip_id.message_post(
                body=_("Trip extended with new requisitions: %s") %
                     ', '.join(self.requisition_ids.mapped('name'))
            )
        return {'type': 'ir.actions.act_window_close'}