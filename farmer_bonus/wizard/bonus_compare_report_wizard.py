# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from datetime import datetime
from dateutil.relativedelta import relativedelta
from collections import defaultdict
import logging

_logger = logging.getLogger(__name__)


class BonusCompareReportWizard(models.TransientModel):
    _name = 'bonus.compare.report.wizard'
    _description = 'Bonus Comparison Report Wizard'

    # Cascading Selections - Region → Area → Company/Chilling Center
    region_id = fields.Many2one('region.region', string='Region', required=True,
                                help="Select the region to filter areas and chilling centers")
    
    area_id = fields.Many2one('area.area', string='Area',
                             domain="[('region_id', '=', region_id)]",
                             help="Select the area to filter chilling centers (leave empty for all areas)")
    
    chilling_center_id = fields.Many2one('res.company', string='Chilling Center',
                                         domain="[('is_chilling_center', '=', True), ('area_id', '=', area_id)]",
                                         help="Select chilling center (leave empty for all in selected area/region)")

    # Bonus Period Selection
    bonus_time_range_id = fields.Many2one('bonus.time.range', string='Bonus Period',
                                         required=True,
                                         help="Select the bonus time range to compare")
    
    # Report Options
    include_inactive_farmers = fields.Boolean(string='Include Inactive Farmers',
                                             default=False,
                                             help="Include farmers who are currently inactive")
    
    group_by_cp = fields.Boolean(string='Group by Collection Point',
                                 default=True,
                                 help="Group farmers by their collection point (CP)")
    
    show_month_details = fields.Boolean(string='Show Month Details',
                                       default=True,
                                       help="Show month-by-month collection details")

    @api.onchange('region_id')
    def _onchange_region_id(self):
        """Clear area and chilling center when region changes"""
        if self.region_id:
            # Reset area if it doesn't belong to the new region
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
            # Reset chilling center if it doesn't belong to the new area
            if self.chilling_center_id and self.chilling_center_id.area_id != self.area_id:
                self.chilling_center_id = False
        else:
            self.chilling_center_id = False

    def action_generate_report(self):
        """Generate the bonus comparison report data"""
        self.ensure_one()
        
        # Validate selections
        if not self.bonus_time_range_id:
            raise UserError(_("Please select a bonus period."))
        
        # Get the report data
        report_data = self._prepare_report_data()
        
        # Return the action to display the report (you'll implement the qweb part)
        # return {
        #     'type': 'ir.actions.report',
        #     'report_name': 'farmer_bonus.bonus_compare_report_template',
        #     'report_type': 'qweb-pdf',
        #     'data': report_data,
        #     'context': self.env.context,
        # }

        return self.env.ref('farmer_bonus.action_bonus_compare_report').report_action(self, data=report_data)

    def action_generate_preview(self):
        """Generate preview data for the report (for testing/debugging)"""
        self.ensure_one()
        report_data = self._prepare_report_data()
        
        # For now, log the data structure
        _logger.info("=" * 80)
        _logger.info("BONUS COMPARISON REPORT DATA")
        _logger.info("=" * 80)
        _logger.info(f"Report Header: {report_data['header']}")
        _logger.info(f"Number of CPs: {len(report_data['cp_data'])}")
        
        for cp_code, cp_info in report_data['cp_data'].items():
            _logger.info(f"\nCP: {cp_code} - {cp_info['name']}")
            _logger.info(f"  Number of farmers: {len(cp_info['farmers'])}")
            for farmer in cp_info['farmers'][:3]:  # Log first 3 farmers
                _logger.info(f"    Farmer: {farmer['name']} ({farmer['code']})")
                _logger.info(f"      Monthly Collections: {farmer['monthly_collections']}")
        
        _logger.info("=" * 80)
        
        raise UserError(_("Report data generated successfully! Check server logs for preview data."))

    def _prepare_report_data(self):
        """
        Prepare the complete report data organized by CP
        
        Returns:
            dict: {
                'header': {...},  # Report header information
                'cp_data': {
                    'CP001': {
                        'code': 'CP001',
                        'name': 'CP Name',
                        'farmers': [
                            {
                                'farmer_id': 123,
                                'name': 'Farmer Name',
                                'code': 'F001',
                                'monthly_collections': {
                                    'Jan': 100.50,
                                    'Feb': 120.75,
                                    'Mar': 110.25
                                },
                                'total_collection': 331.50,
                                'month_to_month_percentages': {
                                    'Jan-Feb': 20.15,
                                    'Feb-Mar': -8.65
                                },
                                'eligible': True,
                                'net_bonus': 5000.00
                            },
                            ...
                        ],
                        'total_farmers': 150,
                        'total_collection': 50000.00,
                        'total_bonus': 750000.00
                    },
                    ...
                }
            }
        """
        self.ensure_one()
        
        # Get bonus period details
        bonus_period = self.bonus_time_range_id
        
        # Get the list of companies/chilling centers to process
        companies = self._get_target_companies()
        
        if not companies:
            raise UserError(_("No chilling centers found matching the selected criteria."))
        
        # Get all months in the bonus period
        months_list = self._get_months_in_period(bonus_period.date_start, bonus_period.date_end)
        
        # Prepare header information
        header = {
            'report_title': 'Bonus Comparison Report',
            'region': self.region_id.name,
            'area': self.area_id.name if self.area_id else 'All Areas',
            'chilling_center_code': ', '.join(companies.mapped('cc_code')) if companies else '',
            'chilling_center_name': ', '.join(companies.mapped('name')) if companies else '',
            'chilling_centers': ', '.join(companies.mapped('name')) if self.chilling_center_id else 'All Centers',
            'bonus_period': bonus_period.name,
            'period_start': bonus_period.date_start.strftime('%d-%b-%Y'),
            'period_end': bonus_period.date_end.strftime('%d-%b-%Y'),
            'generated_date': datetime.now().strftime('%d-%b-%Y %H:%M:%S'),
            'generated_by': self.env.user.name,
            'months': months_list,  # List includes previous month + bonus period months e.g. ['Dec', 'Jan', 'Feb', 'Mar']
            'bonus_period_months': len(months_list) - 1,  # Actual bonus period months (excluding previous month)
        }
        
        # Get farmer bonuses for the selected criteria
        farmer_bonuses = self._get_farmer_bonuses(companies, bonus_period)
        print('farmer_bonuses', farmer_bonuses)
        print('months_list', months_list)
        print('bonus_period', bonus_period)
        print('companies', companies)
        print('self.include_inactive_farmers', self.include_inactive_farmers)
        print('self.group_by_cp', self.group_by_cp)
        print('self.show_month_details', self.show_month_details)
        print('self.env.user.company_id', self.env.user.company_id)
        print('self.env.user.company_id.region_id', self.env.user.company_id.region_id)
        print('self.env.user.company_id.area_id', self.env.user.company_id.area_id)
        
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
        """Get the list of companies/chilling centers based on selections"""
        if self.chilling_center_id:
            return self.chilling_center_id
        elif self.area_id:
            return self.env['res.company'].search([
                ('is_chilling_center', '=', True),
                ('area_id', '=', self.area_id.id)
            ])
        else:
            return self.env['res.company'].search([
                ('is_chilling_center', '=', True),
                ('region_id', '=', self.region_id.id)
            ])

    def _get_months_in_period(self, start_date, end_date):
        """
        Get list of unique months in the period INCLUDING the previous month

        Returns:
            list: ['Dec', 'Jan', 'Feb', 'Mar'] (if bonus period is Jan-Mar)
        """
        months = []

        # Start from the month BEFORE the bonus period
        current_date = (start_date.replace(day=1) - relativedelta(months=1))
        end_month = end_date.replace(day=1)
        
        while current_date <= end_month:
            month_name = current_date.strftime('%b')
            if month_name not in months:
                months.append(month_name)
            current_date += relativedelta(months=1)
        
        return months

    def _get_farmer_bonuses(self, companies, bonus_period):
        """
        Get all farmer bonuses for the selected companies and bonus period
        INCLUDING bonuses from the previous month

        Returns:
            recordset: farmer.bonus records
        """
        # Calculate the start of the previous month
        previous_month_start = (bonus_period.date_start.replace(day=1) - relativedelta(months=1))

        domain = [
            ('chilling_center_id', 'in', companies.ids),
            ('start_date', '>=', previous_month_start),  # Include previous month
            ('end_date', '<=', bonus_period.date_end),
            ('state', 'not in', ['draft', 'cancelled']),  # Only confirmed/approved/posted/paid bonuses
        ]
        
        # Add farmer active status filter
        if not self.include_inactive_farmers:
            domain.append(('farmer_id.active_status', '=', 'active'))
        
        return self.env['farmer.bonus'].search(domain, order='farmer_id, start_date')

    def _organize_by_cp(self, farmer_bonuses, months_list, bonus_period):
        """
        Organize farmer bonus data by Collection Point (CP)
        
        Args:
            farmer_bonuses: recordset of farmer.bonus
            months_list: list of month names
            bonus_period: bonus.time.range record
            
        Returns:
            dict: {cp_code: {cp_info, farmers: [...]}}
        """
        cp_data = defaultdict(lambda: {
            'code': '',
            'name': '',
            'warehouse_id': False,
            'farmers': [],
            'total_farmers': 0,
            'total_collection': 0.0,
            'total_bonus': 0.0
        })
        
        # Group bonuses by farmer
        farmer_bonus_map = defaultdict(list)
        for bonus in farmer_bonuses:
            farmer_bonus_map[bonus.farmer_id.id].append(bonus)
        
        # Process each farmer
        for farmer_id, bonuses in farmer_bonus_map.items():
            farmer = bonuses[0].farmer_id
            
            # Get farmer's collection point
            cp = farmer.collection_point_id
            
            if not cp:
                # Farmer has no CP, skip or put in "No CP" group
                cp_code = 'NO_CP'
                cp_name = 'No Collection Point'
                cp_id = False
            else:
                cp_code = cp.code or cp.name or f'CP_{cp.id}'
                cp_name = cp.name
                cp_id = cp.id
            
            # Initialize CP if not exists
            if not cp_data[cp_code]['code']:
                cp_data[cp_code]['code'] = cp_code
                cp_data[cp_code]['name'] = cp_name
                cp_data[cp_code]['warehouse_id'] = cp_id
            
            # Get farmer data with monthly collections
            farmer_data = self._get_farmer_data(farmer, bonuses, months_list, bonus_period)
            
            # Add to CP's farmer list
            cp_data[cp_code]['farmers'].append(farmer_data)
            cp_data[cp_code]['total_farmers'] += 1
            cp_data[cp_code]['total_collection'] += farmer_data['total_collection']
            cp_data[cp_code]['total_bonus'] += farmer_data['total_net_bonus']
        
        # Sort farmers within each CP by name
        for cp_code in cp_data:
            cp_data[cp_code]['farmers'].sort(key=lambda f: f['name'])
        
        return dict(cp_data)

    def _get_farmer_data(self, farmer, bonuses, months_list, bonus_period):
        """
        Get detailed farmer data including monthly collections
        
        Args:
            farmer: res.partner record
            bonuses: list of farmer.bonus records for this farmer
            months_list: list of month names
            bonus_period: bonus.time.range record
            
        Returns:
            dict: {
                'farmer_id': int,
                'name': str,
                'code': str,
                'monthly_collections': {'Jan': 100.50, 'Feb': 120.75, ...},
                'total_collection': float,
                'month_to_month_percentages': {'Jan-Feb': 20.15, ...},
                'eligible': bool,
                'total_net_bonus': float,
                'bonuses': [...]  # List of bonus details
            }
        """
        # Get monthly collections for each bonus
        monthly_collections = defaultdict(float)
        
        for bonus in bonuses:
            month_name = bonus.start_date.strftime('%b')
            monthly_collections[month_name] += bonus.total_milk_collected
        
        # Ensure all months exist (even if 0)
        for month in months_list:
            if month not in monthly_collections:
                monthly_collections[month] = 0.0
        
        # Calculate month-to-month followup percentages
        # Formula: (current_month / previous_month) * 100
        month_to_month_pct = {}
        for i in range(len(months_list) - 1):
            previous_month = months_list[i]
            current_month = months_list[i + 1]

            previous_val = monthly_collections[previous_month]
            current_val = monthly_collections[current_month]

            # Followup percentage: (current / previous) * 100
            if previous_val > 0:
                followup_pct = (current_val / previous_val) * 100
            else:
                followup_pct = 0.0

            month_to_month_pct[f"{previous_month}-{current_month}"] = round(followup_pct, 2)

        # Total collection across all months
        total_collection = sum(monthly_collections.values())
        
        # Get bonus details
        bonus_details = []
        total_net_bonus = 0.0
        is_eligible = True
        
        for bonus in bonuses:
            bonus_details.append({
                'bonus_id': bonus.id,
                'month': bonus.start_date.strftime('%b'),
                'start_date': bonus.start_date.strftime('%d-%b-%Y'),
                'end_date': bonus.end_date.strftime('%d-%b-%Y'),
                'collection': bonus.total_milk_collected,
                'days_poured': bonus.total_milk_collected_days,
                'gross_bonus': bonus.gross_bonus,
                'absence_deduction': bonus.absence_deduction,
                'dues_deduction': bonus.dues_deduction,
                'net_bonus': bonus.net_bonus,
                'amount_to_pay': bonus.amount_to_pay,
                'eligible': bonus.is_eligible,
                'state': bonus.state
            })
            total_net_bonus += bonus.net_bonus
            if not bonus.is_eligible:
                is_eligible = False
        
        return {
            'farmer_id': farmer.id,
            'name': farmer.name,
            'code': farmer.producer_code or '',
            'chilling_center_producer_code': farmer.chilling_center_producer_code or '',
            'mobile': farmer.mobile or '',
            'address': farmer.contact_address or '',
            'monthly_collections': dict(monthly_collections),
            'total_collection': round(total_collection, 2),
            'month_to_month_percentages': month_to_month_pct,
            'eligible': is_eligible,
            'total_net_bonus': round(total_net_bonus, 2),
            'bonuses': bonus_details
        }

    def _compute_summary(self, cp_data):
        """
        Compute overall summary statistics
        
        Args:
            cp_data: dict of CP data
            
        Returns:
            dict: summary statistics
        """
        total_cps = len(cp_data)
        total_farmers = sum(cp['total_farmers'] for cp in cp_data.values())
        total_collection = sum(cp['total_collection'] for cp in cp_data.values())
        total_bonus = sum(cp['total_bonus'] for cp in cp_data.values())
        
        return {
            'total_cps': total_cps,
            'total_farmers': total_farmers,
            'total_collection': round(total_collection, 2),
            'total_bonus': round(total_bonus, 2),
            'avg_collection_per_farmer': round(total_collection / total_farmers, 2) if total_farmers > 0 else 0.0,
            'avg_bonus_per_farmer': round(total_bonus / total_farmers, 2) if total_farmers > 0 else 0.0
        }


class BonusCompareReport(models.AbstractModel):
    """Abstract model for generating the bonus comparison report"""
    _name = 'report.farmer_bonus.bonus_compare_report_template'
    _description = 'Bonus Comparison Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        """
        Prepare values for the report template
        
        This method will be called by the reporting engine.
        You'll receive the prepared data here and can pass it to your qweb template.
        """
        if not data:
            raise UserError(_("No data provided for report generation."))
        
        return {
            'doc_ids': docids,
            'doc_model': 'bonus.compare.report.wizard',
            'data': data,
            'header': data.get('header', {}),
            'cp_data': data.get('cp_data', {}),
            'summary': data.get('summary', {}),
        }

