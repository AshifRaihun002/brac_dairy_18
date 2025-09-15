# -*- coding: utf-8 -*-
# from odoo import http


# class FleetTrip(http.Controller):
#     @http.route('/fleet_trip/fleet_trip', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/fleet_trip/fleet_trip/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('fleet_trip.listing', {
#             'root': '/fleet_trip/fleet_trip',
#             'objects': http.request.env['fleet_trip.fleet_trip'].search([]),
#         })

#     @http.route('/fleet_trip/fleet_trip/objects/<model("fleet_trip.fleet_trip"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('fleet_trip.object', {
#             'object': obj
#         })

