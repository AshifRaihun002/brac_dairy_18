# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from datetime import datetime
from collections import defaultdict
import logging

_logger = logging.getLogger(__name__)


class ExcessBonusReportWizard(models.TransientModel):
    _name = 'excess.bonus.report.wizard'
    _description = 'Excess Bonus Report Wizard'

    # Company Selection (Chilling Center)
    chilling_center_id = fields.Many2one(
        'res.company',
        string='Chilling Center',
        required=True,
        domain=[('is_chilling_center', '=', True)],
        default=lambda self: self.env.company,
        help="Select the chilling center for the report"
    )
    
    # Bonus Period Selection
    bonus_time_range_id = fields.Many2one(
        'bonus.time.range',
        string='Bonus Period',
        required=True,
        domain=[('purpose', '=', 'bonus')],
        help="Select the bonus time range for the report"
    )

    def action_generate_report(self):
        """Generate the excess bonus report"""
        self.ensure_one()
        
        # Validate selections
        if not self.bonus_time_range_id:
            raise UserError(_("Please select a bonus period."))
        
        if not self.chilling_center_id:
            raise UserError(_("Please select a chilling center."))
        
        # Get the report data
        report_data = self._prepare_report_data()
        
        # Return the report action
        return self.env.ref('farmer_bonus.action_excess_bonus_report').report_action([], data=report_data)

    def action_generate_preview(self):
        """Generate preview data for the report (for testing/debugging)"""
        self.ensure_one()
        report_data = self._prepare_report_data()
        
        # Log the data structure
        _logger.info("=" * 80)
        _logger.info("EXCESS BONUS REPORT DATA")
        _logger.info("=" * 80)
        _logger.info(f"Report Header: {report_data['header']}")
        _logger.info(f"Number of months: {len(report_data.get('months', []))}")
        _logger.info(f"Months data: {report_data.get('months', [])}")
        _logger.info(f"Number of farmers: {len(report_data['farmers'])}")
        
        for farmer in report_data['farmers'][:5]:  # Log first 5 farmers
            _logger.info(f"\nFarmer: {farmer['name']} ({farmer['code']})")
            _logger.info(f"  Total Collection: {farmer['total_collection']}")
            _logger.info(f"  Months Data: {farmer.get('months_data', [])}")
            _logger.info(f"  Gross Bonus: {farmer['gross_bonus']}")
            _logger.info(f"  Total Paid: {farmer['total_paid']}")
            _logger.info(f"  Excess: {farmer['excess']}")
        
        _logger.info(f"\nSummary: {report_data['summary']}")
        _logger.info("=" * 80)
        
        raise UserError(_("Report data generated successfully! Check server logs for preview data."))

    def _prepare_report_data(self):
        """
        Prepare the complete report data
        
        Returns:
            dict: {
                'header': {...},  # Report header information
                'farmers': [...],  # List of farmer data
                'summary': {...},   # Summary totals
                'months': [...]   # List of months in the period
            }
        """
        self.ensure_one()
        
        bonus_period = self.bonus_time_range_id
        company = self.chilling_center_id
        
        # Get months in the bonus period
        months = self._get_period_months(bonus_period)

        # Prepare header information
        header = {
            'report_title': 'Excess Bonus Report',
            'chilling_center_code': getattr(company, 'code', company.name) or company.name,
            'chilling_center_name': company.name,
            'region': company.region_id.name if company.region_id else '',
            'area': company.area_id.name if company.area_id else '',
            'bonus_period': bonus_period.name,
            'period_start': bonus_period.date_start.strftime('%d-%b-%Y'),
            'period_end': bonus_period.date_end.strftime('%d-%b-%Y'),
            'generated_date': datetime.now().strftime('%d-%b-%Y %H:%M:%S'),
            'generated_by': self.env.user.name,
        }
        
        # Get farmer data
        farmers_data = self._get_farmers_data(company, bonus_period, months)

        if not farmers_data:
            raise UserError(_("No farmer data found for the selected criteria."))
        
        # Compute summary
        summary = self._compute_summary(farmers_data)
        
        return {
            'header': header,
            'farmers': farmers_data,
            'summary': summary,
            'months': months
        }

    def _get_period_months(self, bonus_period):
        """
        Get list of months in the bonus period

        Returns:
            list: [{'name': 'Jan', 'start_date': date, 'end_date': date}, ...]
        """
        months = []
        current_date = bonus_period.date_start

        while current_date <= bonus_period.date_end:
            # Get first and last day of current month within period
            from calendar import monthrange
            _, last_day = monthrange(current_date.year, current_date.month)
            month_end = current_date.replace(day=last_day)

            # Adjust for period boundaries
            month_start = max(current_date.replace(day=1), bonus_period.date_start)
            month_end = min(month_end, bonus_period.date_end)

            months.append({
                'name': current_date.strftime('%b'),
                'full_name': current_date.strftime('%B'),
                'start_date': month_start,  # Keep as date for Python processing
                'end_date': month_end,      # Keep as date for Python processing
                'start_date_str': month_start.strftime('%Y-%m-%d'),  # String for QWeb
                'end_date_str': month_end.strftime('%Y-%m-%d'),      # String for QWeb
            })

            # Move to next month
            if current_date.month == 12:
                current_date = current_date.replace(year=current_date.year + 1, month=1, day=1)
            else:
                current_date = current_date.replace(month=current_date.month + 1, day=1)

        return months

    def _get_farmers_data(self, company, bonus_period, months):
        """
        Get all farmers' data with total collection, gross bonus, and paid amounts
        
        Returns:
            list: [{farmer_id, name, code, total_collection, gross_bonus, total_paid, excess, category, months_data, ...}, ...]
        """
        farmers_data = []
        
        # Get all farmer bonuses for this period and company
        farmer_bonuses = self.env['farmer.bonus'].search([
            ('chilling_center_id', '=', company.id),
            ('start_date', '>=', bonus_period.date_start),
            ('end_date', '<=', bonus_period.date_end),
            ('state', 'not in', ['draft', 'cancelled']),
        ], order='farmer_id, start_date')
        
        if not farmer_bonuses:
            return []
        
        # Group bonuses by farmer
        farmer_bonus_map = defaultdict(list)
        for bonus in farmer_bonuses:
            farmer_bonus_map[bonus.farmer_id.id].append(bonus)
        
        # Process each farmer
        for farmer_id, bonuses in farmer_bonus_map.items():
            farmer = bonuses[0].farmer_id
            
            # Calculate total collection and gross bonus from farmer.bonus records
            total_collection = sum(bonus.total_milk_collected for bonus in bonuses)
            gross_bonus = sum(bonus.gross_bonus for bonus in bonuses)
            
            # Get milk collection lines for this farmer in this period to calculate avg fat/snf
            milk_collections = self.env['milk.collection.line'].search([
                ('partner_id', '=', farmer_id),
                ('collection_date', '>=', bonus_period.date_start),
                ('collection_date', '<=', bonus_period.date_end),
                ('state', '=', 'complete')
            ])

            # Calculate average fat and SNF weighted by quantity
            total_fat = sum(line.fat * line.quantity for line in milk_collections if line.quantity > 0)
            total_snf = sum(line.snf * line.quantity for line in milk_collections if line.quantity > 0)
            total_qty = sum(line.quantity for line in milk_collections)
            avg_fat = (total_fat / total_qty) if total_qty > 0 else 0.0
            avg_snf = (total_snf / total_qty) if total_qty > 0 else 0.0

            # Calculate days poured - unique dates where milk was collected
            unique_dates = set(milk_collections.mapped('collection_date'))
            days_poured = len(unique_dates)

            # Calculate total paid amount from batch lines with eligible/non-eligible split
            # Get all batch lines for this farmer in this period
            batch_lines = self.env['farmer.bonus.batch.line'].search([
                ('farmer_id', '=', farmer_id),
                ('batch_id.chilling_center_ids', 'in', company.id),
                ('batch_id.bonus_time_range_id', '=', bonus_period.id),
            ])

            # Calculate eligible and non-eligible paid amounts
            eligible_paid = sum(line.paid_amount for line in batch_lines if line.batch_id.generation_type == 'eligible')
            non_eligible_paid = sum(line.paid_amount for line in batch_lines if line.batch_id.generation_type == 'non_eligible')
            total_paid = eligible_paid + non_eligible_paid

            # Calculate excess (paid - gross)
            excess = total_paid - gross_bonus
            
            # Determine category: farmer or society_manager
            category = 'Society Manager' if farmer.is_society_manager else 'Farmer'

            # Get collection point info
            cp_id = farmer.collection_point_id.id if farmer.collection_point_id else False
            cp_code = farmer.collection_point_id.code if farmer.collection_point_id else 'NO CP'
            cp_name = farmer.collection_point_id.name if farmer.collection_point_id else 'No Collection Point'

            # Get month-wise data
            months_data = self._get_farmer_month_data(farmer_id, months, company.id, bonus_period.id)

            farmers_data.append({
                'farmer_id': farmer.id,
                'name': farmer.name,
                'code': farmer.producer_code or farmer.chilling_center_producer_code or '',
                'mobile': farmer.mobile or '',
                'cp_id': cp_id,
                'cp_code': cp_code,
                'cp_name': cp_name,
                'total_collection': round(total_collection, 2),
                'avg_fat': round(avg_fat, 2),
                'avg_snf': round(avg_snf, 2),
                'gross_bonus': round(gross_bonus, 2),
                'eligible_paid': round(eligible_paid, 2),
                'non_eligible_paid': round(non_eligible_paid, 2),
                'total_paid': round(total_paid, 2),
                'excess': round(excess, 2),
                'bonus_per_liter': bonuses[0].bonus_per_liter if bonuses else 0.0,
                'days_poured': days_poured,
                'category': category,
                'months_data': months_data,
            })
        
        # Sort by collection point, then by farmer name
        farmers_data.sort(key=lambda f: (f['cp_code'], f['name']))

        return farmers_data

    def _get_farmer_month_data(self, farmer_id, months, company_id, bonus_period_id):
        """
        Get month-wise collection data for a farmer from milk.collection.line

        Returns:
            list: [{'ltr': 0, 'tk': 0}, ...] for each month
        """
        months_data = []

        for month in months:
            # Get actual milk collection for this specific month from milk.collection.line
            milk_collections = self.env['milk.collection.line'].search([
                ('partner_id', '=', farmer_id),
                ('collection_date', '>=', month['start_date']),
                ('collection_date', '<=', month['end_date']),
                ('state', '=', 'complete')
            ])

            # Sum the quantity (liters) for this month
            month_ltr = sum(line.quantity for line in milk_collections)

            # For TK, we'll leave it 0 as it's not needed in the report
            # (only showing Ltr in month columns, TK shown in TOTAL TK column)
            month_tk = 0.0

            months_data.append({
                'ltr': round(month_ltr, 2),
                'tk': round(month_tk, 2),
            })

        return months_data

    def _compute_summary(self, farmers_data):
        """
        Compute overall summary statistics
        
        Args:
            farmers_data: list of farmer data dicts
            
        Returns:
            dict: summary statistics
        """
        total_farmers = len(farmers_data)
        total_collection = sum(f['total_collection'] for f in farmers_data)
        total_gross_bonus = sum(f['gross_bonus'] for f in farmers_data)
        total_paid = sum(f['total_paid'] for f in farmers_data)
        total_excess = sum(f['excess'] for f in farmers_data)
        
        return {
            'total_farmers': total_farmers,
            'total_collection': round(total_collection, 2),
            'total_gross_bonus': round(total_gross_bonus, 2),
            'total_paid': round(total_paid, 2),
            'total_excess': round(total_excess, 2),
        }


class ExcessBonusReport(models.AbstractModel):
    """Abstract model for generating the excess bonus report"""
    _name = 'report.farmer_bonus.excess_bonus_report_template'
    _description = 'Excess Bonus Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        """
        Prepare values for the report template
        """
        if not data:
            raise UserError(_("No data provided for report generation."))
        
        return {
            'doc_ids': docids,
            'doc_model': 'excess.bonus.report.wizard',
            'data': data,
            'header': data.get('header', {}),
            'farmers': data.get('farmers', []),
            'summary': data.get('summary', {}),
            'months': data.get('months', []),
        }

