
from odoo import models
from datetime import datetime

class DriverActivityLogXlsx(models.AbstractModel):
    _name = 'report.fleet_trip.report_driver_activity_log_xlsx'
    _inherit = 'report.report_xlsx.abstract'
    _description = 'Driver Activity XLSX Report'

    def generate_xlsx_report(self, workbook, data, objs):
        sheet = workbook.add_worksheet("Driver Activity Log")
        bold = workbook.add_format({'bold': True, 'bg_color': 'cyan'})
        title_act = workbook.add_format({'bold': True, 'bg_color': 'cyan', 'align': 'center', 'valign': 'vcenter'})

        # sheet.write(0, 0, 'Driver Activity Log', bold)
        sheet.write(1, 0, f"Start Date: {datetime.today().strftime('%m/%d/%Y')}")
        headers = ['S.L', 'PIN', 'Driver Name', 'Activity Date', 'Activity Type', 'Helper', 'Issued By', 'Remarks']
        sheet.merge_range(0, 0, 0, len(headers), 'Driver Activity Log', title_act)

        for col, header in enumerate(headers):
            sheet.write(3, col, header, bold)

        for row, obj in enumerate(objs, start=4):
            sheet.write(row, 0, row - 3)
            sheet.write(row, 1, obj.pin or '')
            sheet.write(row, 2, obj.driver_id.name or '')
            sheet.write(row, 3, obj.activity_date.strftime('%Y-%m-%d') if obj.activity_date else '')
            sheet.write(row, 4, dict(obj._fields['activity_type'].selection).get(obj.activity_type, ''))
            sheet.write(row, 5, obj.helper_id.name if obj.helper_id else '')
            sheet.write(row, 6, obj.issued_by.name or '')
            sheet.write(row, 7, obj.remarks or '')
