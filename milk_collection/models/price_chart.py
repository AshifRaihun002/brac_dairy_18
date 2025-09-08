from odoo import models, fields, api, _
from odoo.exceptions import UserError

class MilkPriceChart(models.Model):
    _name = 'milk.price.chart'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Milk Price Chart'

    name = fields.Char(string='Name', required=True)
    line_ids = fields.One2many('milk.price.chart.line', 'chart_id', string="Price Lines")


class MilkPriceChartLine(models.Model):
    _name = 'milk.price.chart.line'
    _description = 'Milk Price Chart Line'

    chart_id = fields.Many2one('milk.price.chart', string="Price Chart", required=True, ondelete='cascade')
    fat = fields.Float(string="Fat", required=True)
    clr = fields.Float(string="CLR", required=True)
    price = fields.Float(string="Price", required=True)

    def unlink(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_('You are not allowed to delete!'))

        return super().unlink()
