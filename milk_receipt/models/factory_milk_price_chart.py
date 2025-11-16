from odoo import models, fields, api, _
from odoo.exceptions import UserError

class FactoryMilkPriceChart(models.Model):
    _name = 'factory.milk.price.chart'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Milk Price Chart'

    name = fields.Char(string='Price Chart Name', required=True)
    company_id = fields.Many2one('res.company', string="Company Name", required=True, tracking=True,
                                         domain="[('is_chilling_center', '=', True)]",
                                         default=lambda self: self.env.company.id)
    factory_line_ids = fields.One2many('factory.milk.price.chart.line', 'price_chart_id', string="Price Lines")
    is_active = fields.Boolean(string="Is Active", default=True)

    # @api.constrains('is_active')
    # def _check_is_active(self):
    #     for record in self:
    #         if record.is_active:
    #             if self.search_count([('is_active', '=', True), ('id', '!=', record.id)]) > 0:
    #                 raise UserError(_("Only one price chart can be active at a time."))

class MilkPriceChartLine(models.Model):
    _name = 'factory.milk.price.chart.line'
    _description = 'Milk Price Chart Line'

    price_chart_id = fields.Many2one('factory.milk.price.chart', string="Price Chart", required=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', string="Company Name", related='price_chart_id.company_id',
                                         store=True)
    fat_amount = fields.Float(string="Fat Amount", required=True)
    clr_amount = fields.Float(string="CLR Amount", required=True)
    price_amount = fields.Float(string="Price Amount", required=True)

    def unlink(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_('You are not allowed to delete this record!\nOnly ERP Manager can delete this record.'))

        return super().unlink()
