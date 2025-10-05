from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
from datetime import datetime


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    indent_id = fields.Many2one('indent.process', string='Indent Process')
    indent_priority = fields.Selection(
        [('low', 'Low'), ('normal', 'Normal'), ('high', 'High'), ('urgent', 'Urgent')
         ], string='Indent Priority', default='low', tracking=True
    )

    def button_validate(self):
        for picking in self:
            if picking.indent_id and picking.indent_id.requesting_department_id:
                user_dept = self.env.user.employee_id.department_id
                if user_dept != picking.indent_id.requesting_department_id:
                    raise UserError(_(
                        "Only the requesting department (%s) can confirm receipt of this transfer."
                    ) % picking.indent_id.requesting_department_id.name)
        return super().button_validate()