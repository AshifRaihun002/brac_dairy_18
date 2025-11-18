from odoo import models, fields, api, _
from collections import defaultdict


class MilkChallanFactoryQCReportWizard(models.TransientModel):
    _name = 'daily.milk.received.statement.report'
    _description = 'Daily Milk Received Statement Report'

    start_date = fields.Date(string="Start Date")
    end_date = fields.Date(string="End Date")
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

    def get_report_data(self):
        self.ensure_one()
        domain = []
        if self.start_date and self.end_date:
            domain.extend([('unloading_date_time', '>=', self.start_date), ('unloading_date_time', '<=', self.end_date)])

        return self.env['milk.unloading'].search(domain)

    def print_pdf(self):
        """Generate milk receive pdf report"""
        self.ensure_one()
        records = self.get_report_data()
        datas = {
            'start_date': self.start_date.strftime('%d-%m-%Y') if self.start_date else '',
            'end_date': self.end_date.strftime('%d-%m-%Y') if self.end_date else '',
        }
        return self.env.ref('milk_receipt.action_milk_collection_report_template').report_action(records, data=datas)
