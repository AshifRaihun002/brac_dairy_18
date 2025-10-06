from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError
from datetime import datetime


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    indent_id = fields.Many2one('indent.process', string='Indent Process')
    priority = fields.Selection(
        selection_add=[
            ('1', 'Low'),
            ('2', 'High'),
            ('3', 'Urgent'),
        ], ondelete={'1': 'set default', '2': 'set default', '3': 'set default'}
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