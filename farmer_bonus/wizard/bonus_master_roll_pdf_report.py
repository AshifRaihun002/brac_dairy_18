from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import datetime
from dateutil.relativedelta import relativedelta
from collections import defaultdict
import logging

_logger = logging.getLogger(__name__)


class BonusMasterRollWizard(models.TransientModel):
    _name = 'bonus.master.roll.wizard'
    _description = 'Bonus Master Roll Wizard'

    # Cascading Selections - Region → Area → Chilling Center → Collection Point
    region_id = fields.Many2one('region.region', string='Region', required=True,
                                help="Select the region to filter areas and chilling centers")

    area_id = fields.Many2one('area.area', string='Area', required=True,
                             domain="[('region_id', '=', region_id)]",
                             help="Select the area to filter chilling centers")

    chilling_center_id = fields.Many2one('res.company', string='Chilling Center', required=True,
                                         domain="[('is_chilling_center', '=', True), ('area_id', '=', area_id)]",
                                         help="Select chilling center")

    collection_point_id = fields.Many2one('stock.warehouse', string='Collection Point', required=True,
                                          domain="[('company_id', '=', chilling_center_id)]",
                                          help="Select collection point within the chilling center")

    # Bonus Period Selection
    bonus_time_range_id = fields.Many2one('bonus.time.range', string='Bonus Period',
                                         required=True, domain="[('purpose', '=', 'bonus')]",
                                         help="Select the bonus time range to generate the master roll")

    @api.onchange('region_id')
    def _onchange_region_id(self):
        """Clear area and chilling center when region changes"""
        if self.region_id:
            if self.area_id and self.area_id.region_id != self.region_id:
                self.area_id = False
                self.chilling_center_id = False
        else:
            self.area_id = False
            self.chilling_center_id = False

    @api.onchange('area_id')
    def _onchange_area_id(self):
        """Clear chilling center when area changes"""
        if self.area_id:
            if self.chilling_center_id and self.chilling_center_id.area_id != self.area_id:
                self.chilling_center_id = False
                self.collection_point_id = False
        else:
            self.chilling_center_id = False
            self.collection_point_id = False

    @api.onchange('chilling_center_id')
    def _onchange_chilling_center_id(self):
        """Clear collection point when chilling center changes"""
        if self.chilling_center_id:
            if self.collection_point_id and self.collection_point_id.company_id != self.chilling_center_id:
                self.collection_point_id = False
        else:
            self.collection_point_id = False

    def action_print_bonus_master_roll(self):
        """Generate the Bonus Master Roll PDF report"""
        self.ensure_one()

        if not self.bonus_time_range_id:
            raise UserError(_("Please select a bonus period."))

        # Get the report data
        report_data = self._prepare_report_data()

        return self.env.ref('farmer_bonus.action_bonus_master_roll_report').report_action(self, data=report_data)

    def _prepare_report_data(self):
        """Prepare the complete report data organized by CP"""
        self.ensure_one()

        bonus_period = self.bonus_time_range_id
        companies = self._get_target_companies()

        if not companies:
            raise UserError(_("No chilling centers found matching the selected criteria."))

        # Get all months in the bonus period (without previous month for master roll)
        months_list = self._get_months_in_period(bonus_period.date_start, bonus_period.date_end)

        # Prepare header information
        header = {
            'report_title': 'Bonus Master Roll',
            'region': self.region_id.name,
            'area': self.area_id.name,
            'chilling_center_code': self.chilling_center_id.cc_code or '',
            'chilling_center_name': self.chilling_center_id.name,
            'collection_point_code': self.collection_point_id.code or '',
            'collection_point_name': self.collection_point_id.name,
            'bonus_period': bonus_period.name,
            'period_start': bonus_period.date_start.strftime('%d-%b-%Y'),
            'period_end': bonus_period.date_end.strftime('%d-%b-%Y'),
            'generated_date': datetime.now().strftime('%d-%b-%Y %H:%M:%S'),
            'generated_by': self.env.user.name,
            'months': months_list,
        }

        # Get farmer bonuses
        farmer_bonuses = self._get_farmer_bonuses(companies, bonus_period)

        if not farmer_bonuses:
            raise UserError(_("No farmer bonuses found for the selected criteria."))

        # Organize data by CP
        cp_data = self._organize_by_cp(farmer_bonuses, months_list, bonus_period)

        return {
            'header': header,
            'cp_data': cp_data,
            'summary': self._compute_summary(cp_data)
        }

    def _get_target_companies(self):
        """Get the chilling center (now required)"""
        return self.chilling_center_id

    def _get_months_in_period(self, start_date, end_date):
        """Get list of unique months in the bonus period (without previous month)"""
        months = []
        current_date = start_date.replace(day=1)
        end_month = end_date.replace(day=1)

        while current_date <= end_month:
            month_name = current_date.strftime('%b')
            if month_name not in months:
                months.append(month_name)
            current_date += relativedelta(months=1)

        return months

    def _get_farmer_bonuses(self, companies, bonus_period):
        """Get all farmer bonuses for the selected companies and bonus period"""
        domain = [
            ('chilling_center_id', 'in', companies.ids),
            ('start_date', '>=', bonus_period.date_start),
            ('end_date', '<=', bonus_period.date_end),
            ('state', 'not in', ['draft', 'cancelled']),
        ]

        return self.env['farmer.bonus'].search(domain, order='farmer_id, start_date')

    def _organize_by_cp(self, farmer_bonuses, months_list, bonus_period):
        """Organize farmer bonus data by Collection Point (CP)"""
        cp_data = defaultdict(lambda: {
            'code': '',
            'name': '',
            'warehouse_id': False,
            'farmers': [],
            'total_farmers': 0,
            'total_amount': 0.0,
        })

        # Group bonuses by farmer
        farmer_bonus_map = defaultdict(list)
        for bonus in farmer_bonuses:
            farmer_bonus_map[bonus.farmer_id.id].append(bonus)

        # Process each farmer
        for farmer_id, bonuses in farmer_bonus_map.items():
            farmer = bonuses[0].farmer_id
            cp = farmer.collection_point_id

            # Skip farmers not belonging to the selected CP
            if cp != self.collection_point_id:
                continue

            cp_code = cp.code or cp.name or f'CP_{cp.id}'
            cp_name = cp.name
            cp_id = cp.id

            # Initialize CP if not exists
            if not cp_data[cp_code]['code']:
                cp_data[cp_code]['code'] = cp_code
                cp_data[cp_code]['name'] = cp_name
                cp_data[cp_code]['warehouse_id'] = cp_id

            # Get farmer data with monthly gross bonus amounts
            farmer_data = self._get_farmer_data(farmer, bonuses, months_list)

            # Add to CP's farmer list
            cp_data[cp_code]['farmers'].append(farmer_data)
            cp_data[cp_code]['total_farmers'] += 1
            cp_data[cp_code]['total_amount'] += farmer_data['total_amount']

        # Sort farmers within each CP by name
        for cp_code in cp_data:
            cp_data[cp_code]['farmers'].sort(key=lambda f: f['name'])

        return dict(cp_data)

    def _get_farmer_data(self, farmer, bonuses, months_list):
        """Get detailed farmer data including monthly gross bonus amounts"""
        monthly_amounts = defaultdict(float)

        for bonus in bonuses:
            month_name = bonus.start_date.strftime('%b')
            monthly_amounts[month_name] += bonus.gross_bonus

        # Ensure all months exist (even if 0)
        for month in months_list:
            if month not in monthly_amounts:
                monthly_amounts[month] = 0.0

        # Total amount
        total_amount = sum(monthly_amounts.values())

        return {
            'farmer_id': farmer.id,
            'name': farmer.name,
            'code': farmer.producer_code or '',
            'chilling_center_producer_code': farmer.chilling_center_producer_code or '',
            'mobile': farmer.mobile or '',
            'monthly_amounts': dict(monthly_amounts),
            'total_amount': round(total_amount, 2),
        }

    def _compute_summary(self, cp_data):
        """Compute overall summary statistics"""
        total_cps = len(cp_data)
        total_farmers = sum(cp['total_farmers'] for cp in cp_data.values())
        total_amount = sum(cp['total_amount'] for cp in cp_data.values())

        return {
            'total_cps': total_cps,
            'total_farmers': total_farmers,
            'total_amount': round(total_amount, 2),
            'avg_amount_per_farmer': round(total_amount / total_farmers, 2) if total_farmers > 0 else 0.0,
        }


class ReportBonusMasterRoll(models.AbstractModel):
    """Abstract model for generating the bonus master roll report"""
    _name = 'report.farmer_bonus.bonus_master_roll_template'
    _description = 'Bonus Master Roll Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        """Prepare values for the report template"""
        if not data:
            raise UserError(_("No data provided for report generation."))

        return {
            'doc_ids': docids,
            'doc_model': 'bonus.master.roll.wizard',
            'data': data,
            'header': data.get('header', {}),
            'cp_data': data.get('cp_data', {}),
            'summary': data.get('summary', {}),
        }
