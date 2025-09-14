# -*- coding: utf-8 -*-
# from odoo import http


# class FleetIncident(http.Controller):
#     @http.route('/fleet_incident/fleet_incident', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/fleet_incident/fleet_incident/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('fleet_incident.listing', {
#             'root': '/fleet_incident/fleet_incident',
#             'objects': http.request.env['fleet_incident.fleet_incident'].search([]),
#         })

#     @http.route('/fleet_incident/fleet_incident/objects/<model("fleet_incident.fleet_incident"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('fleet_incident.object', {
#             'object': obj
#         })

