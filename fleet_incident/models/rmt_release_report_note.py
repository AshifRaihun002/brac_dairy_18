from odoo import models, fields

class RmtReleaseNote(models.Model):
    _name = 'rmt.release.note'
    _description = 'RMT Release Note'

    name = fields.Char("RMT No")
    date = fields.Date("Date")
    time = fields.Char("Time")
