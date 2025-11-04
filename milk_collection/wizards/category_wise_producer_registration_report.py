from odoo import models, fields, api
from collections import defaultdict

class CategoryWiseProducerReportWizard(models.TransientModel):
    _name = "category.wise.producer.report.wizard"
    _description = "Category Wise Producer Registration Wizard"

    from_date = fields.Date(string="From Date", required=True, default=fields.Date.context_today)
    to_date = fields.Date(string="To Date", required=True, default=fields.Date.context_today)
    region_id = fields.Many2one("region.region", string="Region")
    area_id = fields.Many2one("area.area", string="Area", domain="[('region_id','=',region_id)]")
    chilling_center_id = fields.Many2one(
        "res.company",
        string="Chilling Center",
        domain="[('is_chilling_center','=',True), ('area_id','=',area_id)]",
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

        # Build domain for producer.registration
        domain = []
        if wizard.region_id:
            domain.append(('region_id', '=', wizard.region_id.id))
        if wizard.area_id:
            domain.append(('area_id', '=', wizard.area_id.id))
        if wizard.chilling_center_id:
            domain.append(('company_id', '=', wizard.chilling_center_id.id))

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
                    cc_partners = partners.filtered(lambda p: p.company_id and p.company_id.name == cc_name)

                    # Counts and sums for CC
                    new_farmer = sum(1 for r in recs if r.producer_type == 'farmer' and r.registration_date and from_date <= r.registration_date <= to_date)
                    new_soc = sum(1 for r in recs if r.producer_type == 'sm' and r.registration_date and from_date <= r.registration_date <= to_date)

                    total_farmer_active = len(cc_partners.filtered(lambda p: p.is_farmer and p.active_status == 'active'))
                    total_farmer_inactive = len(cc_partners.filtered(lambda p: p.is_farmer and p.active_status == 'inactive'))
                    total_soc_active = len(cc_partners.filtered(lambda p: p.is_society_manager and p.active_status == 'active'))
                    total_soc_inactive = len(cc_partners.filtered(lambda p: p.is_society_manager and p.active_status == 'inactive'))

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

                    # Add CC data
                    cc_data = {
                        'cc_name': cc_name,
                        'cc_code': cc_name,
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

                    # Update area totals
                    for key in ['new_farmer', 'new_soc', 'total_farmer_active', 'total_farmer_inactive',
                                'total_soc_active', 'total_soc_inactive', 'milk_given_farmer', 'milk_given_sm', 'milk_given_total']:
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
        }
