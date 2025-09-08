# -*- coding: utf-8 -*-

# from odoo import models, fields, api


# class fleet_management(models.Model):
#     _name = 'fleet_management.fleet_management'
#     _description = 'fleet_management.fleet_management'

#     name = fields.Char()
#     value = fields.Integer()
#     value2 = fields.Float(compute="_value_pc", store=True)
#     description = fields.Text()
#
#     @api.depends('value')
#     def _value_pc(self):
#         for record in self:
#             record.value2 = float(record.value) / 100

