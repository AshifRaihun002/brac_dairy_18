# -*- coding: utf-8 -*-
# from odoo import http


# class FleetExpense(http.Controller):
#     @http.route('/fleet_expense/fleet_expense', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/fleet_expense/fleet_expense/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('fleet_expense.listing', {
#             'root': '/fleet_expense/fleet_expense',
#             'objects': http.request.env['fleet_expense.fleet_expense'].search([]),
#         })

#     @http.route('/fleet_expense/fleet_expense/objects/<model("fleet_expense.fleet_expense"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('fleet_expense.object', {
#             'object': obj
#         })

