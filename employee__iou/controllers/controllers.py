# -*- coding: utf-8 -*-
# from odoo import http


# class EmployeeIou(http.Controller):
#     @http.route('/employee__iou/employee__iou', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/employee__iou/employee__iou/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('employee__iou.listing', {
#             'root': '/employee__iou/employee__iou',
#             'objects': http.request.env['employee__iou.employee__iou'].search([]),
#         })

#     @http.route('/employee__iou/employee__iou/objects/<model("employee__iou.employee__iou"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('employee__iou.object', {
#             'object': obj
#         })

