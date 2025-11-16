from odoo import models, fields, api, _


class MilkChallanFactoryQCReportWizard(models.TransientModel):
    _name = 'milk.receipt.qc.report.wizard'
    _description = 'Milk Challan Factory QC Report Wizard'

    start_date = fields.Date(string="Start Date")
    end_date = fields.Date(string="End Date")
    report_type = fields.Selection([
        ('chalan_wise', 'Chalan Wise'),
        ('cc_wise', 'Chilling Center Wise'),
        ('area_wise', 'Area Wise'),
        ('region_wise', 'Region Wise'),
    ], default='chalan_wise', string="Report Type")
    chalan_ids = fields.Many2many('milk.transfer', string='Challan')
    cc_ids = fields.Many2many('res.company',string="Chilling Center")
    region_ids = fields.Many2many('region.region',string="Region")
    area_ids = fields.Many2many('area.area', string="Area")
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

    def get_report_data(self):
        self.ensure_one()
        domain = []
        if self.start_date and self.end_date:
            domain.extend([('transfer_date', '>=', self.start_date), ('transfer_date', '<=', self.end_date)])

        # Report Type Based Filters
        if self.report_type == 'chalan_wise' and self.chalan_ids:
            domain.append(('id', 'in', self.chalan_ids.ids))

        elif self.report_type == 'cc_wise' and self.cc_ids:
            domain.append(('chilling_center_id', 'in', self.cc_ids.ids))

        elif self.report_type == 'area_wise' and self.area_ids:
            domain.append(('area_id', 'in', self.area_ids.ids))

        elif self.report_type == 'region_wise' and self.region_ids:
            domain.append(('region_id', 'in', self.region_ids.ids))

        return self.env['milk.transfer'].search(domain)

    def print_pdf(self):
        """Generate milk receive pdf report"""
        records = self.get_report_data()
        datas = {
            'start_date': self.start_date,
            'end_date': self.end_date,
            'report_type': self.report_type,
        }
        return self.env.ref('milk_receipt.action_milk_receipt_qc_report').report_action(records, data=datas)
