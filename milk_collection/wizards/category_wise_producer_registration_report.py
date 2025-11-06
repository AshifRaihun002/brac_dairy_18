from odoo import models, fields, api
from collections import defaultdict

class CategoryWiseProducerReportWizard(models.TransientModel):
    _name = "category.wise.producer.report.wizard"
    _description = "Category Wise Producer Registration Wizard"

    from_date = fields.Date(string="From Date", required=True, default=fields.Date.context_today)
    to_date = fields.Date(string="To Date", required=True, default=fields.Date.context_today)
    region_id = fields.Many2one("region.region", string="Region")
    area_id = fields.Many2one("area.area", string="Area", domain="[('region_id','=',region_id)]")
    chilling_center_ids = fields.Many2many(
        "res.company",
        string="Chilling Center",
        domain="[('is_chilling_center','=',True),('area_id','=',area_id)]"
    )

    def action_print_category_report(self):
        return self.env.ref("milk_collection.action_category_wise_producer_report").report_action(self)


class ReportCategoryWiseProducer(models.AbstractModel):
    _name = "report.milk_collection.category_wise_producer_report_template"
    _description = "Category Wise Producer Registration Report"

    @api.model
    def _get_report_values(self, docids, data=None):
        wizard = self.env['category.wise.producer.report.wizard'].browse(docids)
        from_date, to_date = wizard.from_date, wizard.to_date

        # Head office info
        head_office = self.env['res.company'].search([('is_head_office', '=', True)], limit=1)
        if not head_office:
            head_office = self.env.company
        head_office_data = {
            'name': head_office.name or '',
            'address': head_office.partner_id.contact_address or ''
        }

        # Build domain for producer.registration
        domain = []
        if wizard.region_id:
            domain.append(('region_id', '=', wizard.region_id.id))
        if wizard.area_id:
            domain.append(('area_id', '=', wizard.area_id.id))
        if wizard.chilling_center_ids:
            domain.append(('company_id', 'in', wizard.chilling_center_ids.ids))

        producers = self.env['producer.registration'].search(domain, order='region_id,name')

        # Get all relevant partners (farmers or SMs)
        partner_domain = ['|', ('is_farmer', '=', True), ('is_society_manager', '=', True)]
        partners = self.env['res.partner'].search(partner_domain)

        # Group producers by region → area → chilling center
        grouped = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
        for p in producers:
            r = p.region_id.name or 'Undefined Region'
            a = p.area_id.name or 'Undefined Area'
            cc = p.company_id.name if p.company_id else 'No CC'
            grouped[r][a][cc].append(p)

        result = []

        for region_name, areas in grouped.items():
            region_entry = {'region': region_name, 'areas': [], 'totals': {}}
            region_totals = defaultdict(int)

            for area_name, ccs in areas.items():
                area_entry = {'area': area_name, 'centers': [], 'totals': {}}
                area_totals = defaultdict(int)

                for cc_name, recs in ccs.items():
                    # Find chilling center record
                    cc_company = recs[0].company_id if recs and recs[0].company_id else None

                    # Get partners belonging to this CC
                    cc_partners = self.env['res.partner'].search(
                        [('company_id', '=', cc_company.id)]) if cc_company else self.env['res.partner']


                    new_farmer = self.env['res.partner'].search_count([
                        ('is_farmer', '=', True),
                        ('company_id', '=', cc_company.id),
                        ('registration_date', '>=', from_date),
                        ('registration_date', '<=', to_date)
                    ]) if cc_company else 0

                    new_soc = self.env['res.partner'].search_count([
                        ('is_society_manager', '=', True),
                        ('company_id', '=', cc_company.id),
                        ('registration_date', '>=', from_date),
                        ('registration_date', '<=', to_date)
                    ]) if cc_company else 0


                    total_farmer_active = self.env['res.partner'].search_count([
                        ('is_farmer', '=', True),
                        ('company_id', '=', cc_company.id),
                        ('registration_date', '>=', from_date),
                        ('registration_date', '<=', to_date),
                        ('active_status', '=', 'active')
                    ]) if cc_company else 0

                    total_farmer_inactive = self.env['res.partner'].search_count([
                        ('is_farmer', '=', True),
                        ('company_id', '=', cc_company.id),
                        ('registration_date', '>=', from_date),
                        ('registration_date', '<=', to_date),
                        ('active_status', '=', 'inactive')
                    ]) if cc_company else 0

                    total_soc_active = self.env['res.partner'].search_count([
                        ('is_society_manager', '=', True),
                        ('company_id', '=', cc_company.id),
                        ('registration_date', '>=', from_date),
                        ('registration_date', '<=', to_date),
                        ('active_status', '=', 'active')
                    ]) if cc_company else 0

                    total_soc_inactive = self.env['res.partner'].search_count([
                        ('is_society_manager', '=', True),
                        ('company_id', '=', cc_company.id),
                        ('registration_date', '>=', from_date),
                        ('registration_date', '<=', to_date),
                        ('active_status', '=', 'inactive')
                    ]) if cc_company else 0


                    milk_given_farmer = sum(
                        sum(p.milk_collection_line_ids.filtered(
                            lambda l: l.state == 'complete' and from_date <= l.collection_date <= to_date
                        ).mapped('quantity'))
                        for p in cc_partners.filtered(lambda p: p.is_farmer)
                    )

                    milk_given_sm = sum(
                        sum(p.milk_collection_line_ids.filtered(
                            lambda l: l.state == 'complete' and from_date <= l.collection_date <= to_date
                        ).mapped('quantity'))
                        for p in cc_partners.filtered(lambda p: p.is_society_manager)
                    )

                    milk_given_total = milk_given_farmer + milk_given_sm

                    cc_data = {
                        'cc_name': cc_name,
                        'cc_code': cc_company.cc_code if cc_company and hasattr(cc_company, 'cc_code') else '',
                        'new_farmer': new_farmer,
                        'new_soc': new_soc,
                        'total_farmer_active': total_farmer_active,
                        'total_farmer_inactive': total_farmer_inactive,
                        'total_soc_active': total_soc_active,
                        'total_soc_inactive': total_soc_inactive,
                        'milk_given_farmer': milk_given_farmer,
                        'milk_given_sm': milk_given_sm,
                        'milk_given_total': milk_given_total,
                    }

                    # Totals aggregation
                    for key in ['new_farmer', 'new_soc', 'total_farmer_active', 'total_farmer_inactive',
                                'total_soc_active', 'total_soc_inactive', 'milk_given_farmer', 'milk_given_sm',
                                'milk_given_total']:
                        area_totals[key] += cc_data[key]
                        region_totals[key] += cc_data[key]

                    area_entry['centers'].append(cc_data)


                # Attach area totals
                area_entry['totals'] = dict(area_totals)
                region_entry['areas'].append(area_entry)

            # Attach region totals
            region_entry['totals'] = dict(region_totals)
            result.append(region_entry)

        return {
            'doc_ids': docids,
            'doc_model': 'category.wise.producer.report.wizard',
            'docs': wizard,
            'data': result,
            'from_date': from_date,
            'to_date': to_date,
            'head_office': head_office_data,
        }
