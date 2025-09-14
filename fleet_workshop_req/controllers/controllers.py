# -*- coding: utf-8 -*-
# from odoo import http


# class FleetWorkshopReq(http.Controller):
#     @http.route('/fleet_workshop_req/fleet_workshop_req', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/fleet_workshop_req/fleet_workshop_req/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('fleet_workshop_req.listing', {
#             'root': '/fleet_workshop_req/fleet_workshop_req',
#             'objects': http.request.env['fleet_workshop_req.fleet_workshop_req'].search([]),
#         })

#     @http.route('/fleet_workshop_req/fleet_workshop_req/objects/<model("fleet_workshop_req.fleet_workshop_req"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('fleet_workshop_req.object', {
#             'object': obj
#         })

