from odoo import models,fields, api, _
from odoo.exceptions import ValidationError

class AssignedPerosn(models.Model):
    _name='req.assigned.person'
    _description='Assigned Responsible Person'

    responsible_person= fields.Many2one('hr.employee', string='Responsible Person', copy=False)
    requisition_line_ids = fields.Many2many(
        'brac.purchase.requisition.line',
        string='Requisition Lines'
    )

    # def action_assign_responsible_person(self):
    #     self.ensure_one()
    #     if self.requisition_line_ids and self.responsible_person:
    #         # Update responsible person for all selected lines
    #         self.requisition_line_ids.write({
    #             'responsible_person': self.responsible_person.id
    #         })
    #
    #         return {
    #             'type': 'ir.actions.client',
    #             'tag': 'display_notification',
    #             'params': {
    #                 'title': 'Success',
    #                 'message': f'Responsible person assigned to {len(self.requisition_line_ids)} line(s)',
    #                 'sticky': False,
    #                 'type': 'success',
    #             }
    #         }
    #     return {'type': 'ir.actions.act_window_close'}
    def action_assign_person(self):
        self.ensure_one()
        if not self.requisition_line_ids or not self.responsible_person:
            return {'type': 'ir.actions.act_window_close'}

        already_assigned = self.requisition_line_ids.filtered(lambda l: l.responsible_person)

        if already_assigned:
            names = ",".join(already_assigned.mapped("product_id.name"))
            raise ValidationError(_(
                "Cannot Assigned Responsible Person.\n"
                "The following lines(s) already have a responsible Person :\n%s") % names

            )

        if self.requisition_line_ids and self.responsible_person:

            self.requisition_line_ids.write({
            'responsible_person': self.responsible_person.id
            })

            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Success',
                    'message': f'Responsible Person assigned to {len(self.requisition_line_ids)} line(s)',
                    'type': 'success',
                    'sticky': False,
                    'next': {'type': 'ir.actions.act_window_close'},
                }
            }
