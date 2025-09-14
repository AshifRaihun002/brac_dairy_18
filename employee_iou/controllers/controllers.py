# -*- coding: utf-8 -*-
# from odoo import http


# class EmployeeIou(http.Controller):
#     @http.route('/employee_iou/employee_iou', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/employee_iou/employee_iou/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('employee_iou.listing', {
#             'root': '/employee_iou/employee_iou',
#             'objects': http.request.env['employee_iou.employee_iou'].search([]),
#         })

#     @http.route('/employee_iou/employee_iou/objects/<model("employee_iou.employee_iou"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('employee_iou.object', {
#             'object': obj
#         })

