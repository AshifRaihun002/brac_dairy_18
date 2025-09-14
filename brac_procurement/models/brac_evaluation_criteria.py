from odoo import api, fields, models, _


class BracEvaluationCriteria(models.Model):
    _name = 'brac.evaluation.criteria'
    _inherit = ['mail.thread']
    _description = 'Brac Evaluation Criteria'

    name = fields.Char(string='Reference', required=True, copy=False)
    brac_evaluation_type = fields.Selection([
        ('financial', "Financial"),
        ('technical', "Technical"),
        ('legal', "Legal"),
    ], default='financial', string="Type", required=True)

    rfq_id = fields.Many2one(
        comodel_name='request.for.quotation',
        string="RFQ Reference",
        required=False,
        index=True,
        copy=False
    )
