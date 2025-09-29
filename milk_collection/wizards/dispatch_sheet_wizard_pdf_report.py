from odoo import models, fields


class DispatchSheetWizard(models.TransientModel):
    _name = "dispatch.sheet.wizard"
    _description = "Dispatch Sheet Wizard"

    date = fields.Date(
        string="Date",
        required=True,
        default=fields.Date.context_today,
    )
    shift = fields.Selection(
        [("am", "AM"), ("pm", "PM")],
        string="Shift",
        required=True,
    )
    region_id = fields.Many2one("region.region", string="Region")
    area_id = fields.Many2one("area.area", string="Area", domain="[('region_id', '=', region_id)]")
    chilling_center_id = fields.Many2one(
        "res.company",
        string="Chilling Center",
        required = True,
        domain="[('is_chilling_center', '=', True), ('area_id', '=', area_id)]",
    )
    collection_point_ids = fields.Many2many(
        "stock.warehouse",
        string="Collection Points", required=True,
        domain="[('company_id', '=', chilling_center_id)]",
    )

    def action_print_dispatch_sheet(self):
        return self.env.ref(
            "milk_collection.action_dispatch_sheet_report"
        ).report_action(self)


class ReportDispatchSheet(models.AbstractModel):
    _name = "report.milk_collection.dispatch_sheet_template"
    _description = "Dispatch Sheet Report"

    def _get_report_values(self, docids, data=None):
        wizard = self.env["dispatch.sheet.wizard"].browse(docids)
        MilkLine = self.env["milk.collection.line"]

        result = []
        for cp in wizard.collection_point_ids:
            lines = MilkLine.search(
                [
                    ("milk_collection_id.warehouse_id", "=", cp.id),
                    ("milk_collection_id.date", "=", wizard.date),
                    ("milk_collection_id.shift", "=", wizard.shift),
                    ("milk_collection_id.chilling_center_id", "=", wizard.chilling_center_id.id),
                ]
            )
            result.append(
                {
                    "cp": cp,
                    "lines": lines,
                    "total_qty": sum(lines.mapped("quantity")),
                    "total_amount": sum(lines.mapped("amount")),
                }
            )

        return {
            "doc_ids": docids,
            "doc_model": "dispatch.sheet.wizard",
            "docs": wizard,
            "collection_points": result,
            "grand_qty": sum(r["total_qty"] for r in result),
            "grand_amount": sum(r["total_amount"] for r in result),
        }
