from odoo import models, fields, api, _
from odoo.exceptions import UserError
import calendar

class BonusMasterRollWizard(models.TransientModel):
    _name = 'bonus.master.roll.wizard'
    _description = 'Bonus Master Roll Wizard'

    bonus_time_range_id = fields.Many2one(
        'bonus.time.range',
        string="Bonus Time Range",
        required=True,
        help="Select the bonus time range to generate the master roll for."
    )

    def action_print_bonus_master_roll(self):
        """Generate the Bonus Master Roll PDF report."""
        if not self.bonus_time_range_id:
            raise UserError(_("Please select a Bonus Time Range."))

        batches = self.env['farmer.bonus.batch'].search([
            ('bonus_time_range_id', '=', self.bonus_time_range_id.id)
        ])

        if not batches:
            raise UserError(_("No Bonus Batches found for the selected time range."))

        batch_lines = self.env['farmer.bonus.batch.line'].search([
            ('batch_id', 'in', batches.ids)
        ])

        if not batch_lines:
            raise UserError(_("No Farmer Bonus Batch Lines found for the selected time range."))

        data = {
            'bonus_time_range_id': self.bonus_time_range_id.id,
            'bonus_time_range_name': self.bonus_time_range_id.name,
            'line_ids': batch_lines.ids,
        }

        return self.env.ref('farmer_bonus.action_bonus_master_roll_report').report_action(None, data=data)


class ReportBonusMasterRoll(models.AbstractModel):
    _name = 'report.farmer_bonus.bonus_master_roll_template'
    _description = 'Bonus Master Roll Report'

    def _get_report_values(self, docids, data=None):
        if not data:
            raise UserError(_("No data provided for report generation."))

        lines = self.env['farmer.bonus.batch.line'].browse(data.get('line_ids', []))
        all_months = set()
        formatted_lines = []

        for line in lines:
            farmer = line.farmer_id

            bonuses = self.env['farmer.bonus'].search([
                ('batch_id', '=', line.batch_id.id),
                ('farmer_id', '=', line.farmer_id.id)
            ])

            month_amounts = {}
            for bonus in bonuses:
                if bonus.end_date:
                    month_name = calendar.month_name[bonus.end_date.month]
                    all_months.add(month_name)
                    month_amounts[month_name] = month_amounts.get(month_name, 0.0) + (bonus.amount_to_pay or 0.0)

            formatted_lines.append({
                'farmer_name': farmer.name or '',
                'farmer_code': farmer.producer_code or '',
                'mobile': farmer.mobile or '',
                'chilling_center': line.chilling_center_id.name or '',
                'month_amounts': month_amounts,
                'total_amount': sum(month_amounts.values()),
            })

        all_months = sorted(list(all_months), key=lambda m: list(calendar.month_name).index(m))

        return {
            'doc_ids': docids,
            'doc_model': 'bonus.master.roll.wizard',
            'data': data,
            'bonus_time_range_name': data.get('bonus_time_range_name'),
            'lines': formatted_lines,
            'all_periods': all_months,
        }
