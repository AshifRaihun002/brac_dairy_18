from odoo import models, fields


class FarmerBillReportWizard(models.TransientModel):
    _name = "farmer.bill.report.wizard"
    _description = "Weekly Milk Bill Report Wizard"

    from_date = fields.Date(
        string="From Date",
        required=True,
        default=fields.Date.context_today,
    )
    to_date = fields.Date(
        string="To Date",
        required=True,
        default=fields.Date.context_today,
    )
    region_id = fields.Many2one("region.region", string="Region")
    area_id = fields.Many2one(
        "area.area",
        string="Area",
        domain="[('region_id', '=', region_id)]"
    )
    chilling_center_id = fields.Many2one(
        "res.company",
        string="Chilling Center",
        domain="[('is_chilling_center', '=', True), ('area_id', '=', area_id)]",
    )
    collection_point_ids = fields.Many2many(
        "stock.warehouse",
        string="Collection Points",
        domain="[('company_id', '=', chilling_center_id)]",
    )

    def action_print_weekly_bill(self):
        """Trigger the report"""
        return self.env.ref(
            "farmer_bill.action_weekly_milk_bill_report"
        ).report_action(self)


class ReportWeeklyMilkBill(models.AbstractModel):
    _name = "report.farmer_bill.weekly_milk_bill_template"
    _description = "Weekly Milk Bill Report"

    def _get_report_values(self, docids, data=None):
        wizard = self.env["farmer.bill.report.wizard"].browse(docids)
        FarmerBillLine = self.env["farmer.bill.line"]

        # Fetch lines matching filters
        # domain = [
        #     ("date", ">=", wizard.from_date),
        #     ("date", "<=", wizard.to_date),
        # ]
        # if wizard.chilling_center_id:
        #     domain.append(("chilling_center_id", "=", wizard.chilling_center_id.id))
        # if wizard.collection_point_ids:
        #     domain.append(("collection_point_id", "in", wizard.collection_point_ids.ids))
        domain = [
            ("date_start", ">=", wizard.from_date),
            ("date", "<=", wizard.to_date),
        ]
        if wizard.chilling_center_id:
            domain.append(("chilling_center_id", "=", wizard.chilling_center_id.id))
        if wizard.collection_point_ids:
            domain.append(("collection_point_id", "in", wizard.collection_point_ids.ids))

        lines = FarmerBillLine.search(domain)

        return {
            "doc_ids": docids,
            "doc_model": "farmer.bill.report.wizard",
            "docs": wizard,
            "lines": lines,
            "total_qty": sum(lines.mapped("total_milk_qty")),
            "total_amount": sum(lines.mapped("total_amount")),
            "total_net": sum(lines.mapped("net_payable")),
        }
