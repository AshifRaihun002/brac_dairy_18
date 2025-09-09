from odoo import models, fields, api, _
from odoo.exceptions import UserError

class MilkPriceChart(models.Model):
    _name = 'milk.price.chart'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Milk Price Chart'

    name = fields.Char(string='Name', required=True)
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center", required=True, tracking=True,
                                         domain="[('is_chilling_center', '=', True)]",
                                         default=lambda self: self.env.company.id)
    line_ids = fields.One2many('milk.price.chart.line', 'chart_id', string="Price Lines")


class MilkPriceChartLine(models.Model):
    _name = 'milk.price.chart.line'
    _description = 'Milk Price Chart Line'

    chart_id = fields.Many2one('milk.price.chart', string="Price Chart", required=True, ondelete='cascade')
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center", related='chart_id.chilling_center_id',
                                         store=True)
    fat = fields.Float(string="Fat", required=True)
    clr = fields.Float(string="CLR", required=True)
    price = fields.Float(string="Price", required=True)

    def unlink(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_('You are not allowed to delete!'))

        return super().unlink()
