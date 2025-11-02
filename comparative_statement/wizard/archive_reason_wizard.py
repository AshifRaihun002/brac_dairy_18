from typing import Dict, List

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class CsArchiveWizard(models.TransientModel):
    _name = 'cs.archive.wizard'
    _description = 'Archive Wizard'

    note = fields.Char(string='Note')

    def fa_review_wizard(self):
        """Archive the Comparative Statement and update related quotation lines."""
        cs_id = self.env.context.get('active_id')
        cs_obj = self.env['comparative.statement'].browse(cs_id)

        if not cs_obj:
            return
        cs_obj.write({
            'active': False,
            'archive_reason': self.note,
            'state': 'cancel',
        })

        quotation_lines = cs_obj.quotation_ids.mapped('qo_line')
        if quotation_lines:
            quotation_lines.write({'is_award': False})

        cs_obj.active = False

