from typing import Dict, List

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class CsArchiveWizard(models.TransientModel):
    _name = 'qo.archive.wizard'
    _description = 'Archive Wizard'

    note = fields.Char(string='Note')

    def qa_reject_wizard(self):
        """Archive the Comparative Statement and update related quotation lines."""
        qo_id = self.env.context.get('active_id')
        qo_obj = self.env['quotation.order'].browse(qo_id)

        if not qo_obj:
            return
        qo_obj.write({
            'reject_reason': self.note,
            'state': 'cancel',
        })

class   QoMakeDraftWizard(models.TransientModel):
    _name = 'qo.make.draft.wizard'
    _description = 'Make Draft Wizard'

    note = fields.Char(string='Note')

    def qa_draft_wizard(self):
        """Archive the Comparative Statement and update related quotation lines."""
        qo_id = self.env.context.get('active_id')
        qo_obj = self.env['quotation.order'].browse(qo_id)

        if not qo_obj:
            return
        qo_obj.write({
            'make_draft_reson': self.note,
            'state': 'draft',
        })
