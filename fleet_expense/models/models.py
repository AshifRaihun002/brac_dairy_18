# -*- coding: utf-8 -*-

# from odoo import models, fields, api


# class fleet_expense(models.Model):
#     _name = 'fleet_expense.fleet_expense'
#     _description = 'fleet_expense.fleet_expense'

#     name = fields.Char()
#     value = fields.Integer()
#     value2 = fields.Float(compute="_value_pc", store=True)
#     description = fields.Text()
#
#     @api.depends('value')
#     def _value_pc(self):
#         for record in self:
#             record.value2 = float(record.value) / 100

