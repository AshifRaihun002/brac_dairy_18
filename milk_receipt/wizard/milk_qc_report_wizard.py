from odoo import models, fields, api, _
from collections import defaultdict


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

    def _summarize_grouped_records(self, records):
        """
        Group and SUM all rows that have same Area/Center/Region/Challan.
        Returns summarized rows only (no sub-lines).
        """
        grouped = defaultdict(lambda: {
            'name': '',
            'chilling_center_qty_ltr': 0.0,
            'factory_qty_ltr': 0.0,
            'fat_chilling_percent': 0.0,
            'fat_factory_percent': 0.0,
            'clr_chilling': 0.0,
            'clr_factory': 0.0,
            'snf_chilling': 0.0,
            'snf_factory': 0.0,
            'factory_salt': 0,
            'factory_sugar': 0,
            'factory_soda': 0,
            'factory_formalin': 0,
            'factory_urea': 0,
            'factory_starch': 0,
            'factory_hydrogen_peroxide': 0,
            'factory_alcohol': 0,
            'factory_extra_fat': 0,
            'acidity_chilling': 0,
            'acidity_factory': 0,
            'total_adulteration': 0,
        })

        for rec in records:

            # -------- Determine group key + name --------
            if self.report_type == "chalan_wise":
                key = rec.id
                name = rec.name or ""

            elif self.report_type == "cc_wise":
                key = rec.chilling_center_id.id
                name = rec.chilling_center_id.name or ""

            elif self.report_type == "area_wise":
                key = rec.area_id.id
                name = rec.area_id.name or ""

            elif self.report_type == "region_wise":
                key = rec.region_id.id
                name = rec.region_id.name or ""

            else:
                key, name = "unknown", "Unknown"

            group = grouped[key]
            group["name"] = name

            # -------- SUM numeric fields --------
            group["chilling_center_qty_ltr"] += rec.chilling_center_qty_ltr or 0
            group["factory_qty_ltr"] += rec.factory_qty_ltr or 0

            group["fat_chilling_percent"] += rec.fat_chilling_percent or 0
            group["fat_factory_percent"] += rec.fat_factory_percent or 0

            group["clr_chilling"] += rec.clr_chilling or 0
            group["clr_factory"] += rec.clr_factory or 0

            group["snf_chilling"] += rec.snf_chilling or 0
            group["snf_factory"] += rec.snf_factory or 0

            group["acidity_chilling"] += rec.acidity_chilling or 0
            group["acidity_factory"] += rec.acidity_factory or 0

            group["factory_salt"] += 1 if rec.factory_salt == 'positive' else 0
            group["factory_sugar"] += 1 if rec.factory_sugar == 'positive' else 0
            group["factory_formalin"] += 1 if rec.factory_sugar == 'positive' else 0
            group["factory_urea"] += 1 if rec.factory_sugar == 'positive' else 0
            group["factory_starch"] += 1 if rec.factory_sugar == 'positive' else 0
            group["factory_hydrogen_peroxide"] += 1 if rec.factory_sugar == 'positive' else 0
            group["factory_extra_fat"] += 1 if rec.factory_sugar == 'positive' else 0
            group["factory_alcohol"] += 1 if rec.factory_alcohol == 'positive' else 0
            group["total_adulteration"] = group["factory_salt"] + group["factory_sugar"] + group["factory_soda"] + group["factory_formalin"] + group["factory_urea"] + group["factory_starch"] + group["factory_hydrogen_peroxide"] + group["factory_extra_fat"]

        # -------- Compute Differences after grouping --------
        final_list = []
        for row in grouped.values():
            row["diff_qty_ltr"] = row["chilling_center_qty_ltr"] - row["factory_qty_ltr"]
            row["fat_diff"] = row["fat_chilling_percent"] - row["fat_factory_percent"]
            row["clr_diff"] = row["clr_chilling"] - row["clr_factory"]
            row["snf_diff"] = row["snf_chilling"] - row["snf_factory"]

            final_list.append(row)

        return final_list

    def print_pdf(self):
        """Generate milk receive pdf report"""
        self.ensure_one()
        records = self.get_report_data()
        grouped_list = self._summarize_grouped_records(records)
        datas = {
            'start_date': self.start_date.strftime('%d-%m-%Y') if self.start_date else '',
            'end_date': self.end_date.strftime('%d-%m-%Y') if self.end_date else '',
            'report_type': self.report_type,
            'grouped_list': grouped_list,
        }
        return self.env.ref('milk_receipt.action_milk_receipt_qc_report').report_action(records, data=datas)
