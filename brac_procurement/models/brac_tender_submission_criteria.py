from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from datetime import datetime


class BracTenderSubmissionCriteria(models.Model):
    _name = 'brac.tender.submission.criteria'
    _inherit = ['mail.thread']
    _description = 'Brac Evaluation Criteria'

    name = fields.Char(string='Tender Criteria', required=True, copy=False)
    tender_submission_type = fields.Selection(
        [
            ('both', "Both"),
            ('farm', "Farm"),
            ('individual', "Individual"),
        ],
        default='farm', string="Type", required=True
    )
