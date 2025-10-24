from datetime import timedelta
from odoo import models, fields, api


class MilkCollectionStatistics(models.Model):
    _name = 'milk.collection.statistics'
    _description = 'Milk Collection Statistics'

    name = fields.Char(string='Name', default='Milk Statistics')

    @api.model
    def get_milk_quantity_statistics(self, filter_type='daily',
                                     region_id=False, area_id=False, chilling_center_id=False):
        """
        Fetch milk quantity statistics based on date filter (daily, weekly, monthly, yearly)
        and location filter (region / area / chilling center).
        """
        today = fields.Date.today()

        collection_domain = [('state', '!=', 'cancel')]

        if chilling_center_id:
            collection_domain.append(('chilling_center_id', '=', int(chilling_center_id)))
        elif area_id:
            collection_domain.append(('area_id', '=', int(area_id)))
        elif region_id:
            collection_domain.append(('region_id', '=', int(region_id)))

        if filter_type == 'daily':
            collection_domain.append(('date', '=', today))
        elif filter_type == 'weekly':
            start_date = today - timedelta(days=6)
            collection_domain += [('date', '>=', start_date), ('date', '<=', today)]
        elif filter_type == 'monthly':
            start_date = today.replace(day=1)
            collection_domain += [('date', '>=', start_date), ('date', '<=', today)]
        elif filter_type == 'yearly':
            start_date = today.replace(month=1, day=1)
            collection_domain += [('date', '>=', start_date), ('date', '<=', today)]
        else:
            return {'labels': [], 'quantities': []}

        collections = self.env['milk.collection'].sudo().search(collection_domain)
        if not collections:
            return {'labels': [], 'quantities': []}

        lines = self.env['milk.collection.line'].sudo().search([
            ('milk_collection_id', 'in', collections.ids)
        ])

        lines_by_collection = {}
        for line in lines:
            lines_by_collection.setdefault(line.milk_collection_id.id, 0.0)
            lines_by_collection[line.milk_collection_id.id] += line.quantity


        labels, quantities = [], []

        if filter_type == 'daily':
            # Morning / Evening
            labels = ['Morning', 'Evening']
            quantities = [0.0, 0.0]
            for col in collections:
                qty = lines_by_collection.get(col.id, 0.0)
                if col.shift.lower() == 'am':
                    quantities[0] += qty
                else:
                    quantities[1] += qty

        elif filter_type == 'weekly':
            start_date = today - timedelta(days=6)
            for i in range(7):
                date = start_date + timedelta(days=i)
                labels.append(date.strftime('%a %d'))
                daily_total = sum(
                    lines_by_collection.get(c.id, 0.0)
                    for c in collections if c.date == date
                )
                quantities.append(daily_total)

        elif filter_type == 'monthly':
            start_date = today.replace(day=1)
            current_date = start_date
            while current_date <= today:
                labels.append(str(current_date.day))
                daily_total = sum(
                    lines_by_collection.get(c.id, 0.0)
                    for c in collections if c.date == current_date
                )
                quantities.append(daily_total)
                current_date += timedelta(days=1)

        elif filter_type == 'yearly':
            labels = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                      'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
            quantities = [0.0] * 12
            for col in collections:
                qty = lines_by_collection.get(col.id, 0.0)
                month_index = col.date.month - 1
                quantities[month_index] += qty

        return {'labels': labels, 'quantities': quantities}


    @api.model
    def get_location_options(self):
        """Return all regions, areas, and chilling centers for dropdown filters."""
        regions = self.env['region.region'].sudo().search([])
        areas = self.env['area.area'].sudo().search([])
        chilling_centers = self.env['res.company'].sudo().search([
            ('is_chilling_center', '=', True)
        ])

        return {
            'regions': [{'id': r.id, 'name': r.name} for r in regions],
            'areas': [{
                'id': a.id,
                'name': a.name,
                'region_id': a.region_id.id if a.region_id else False
            } for a in areas],
            'chilling_centers': [{
                'id': cc.id,
                'name': cc.name,
                'cc_code': getattr(cc, 'cc_code', ''),
                'area_id': getattr(cc, 'area_id', False).id if getattr(cc, 'area_id', False) else False
            } for cc in chilling_centers]
        }

    @api.model
    def get_statistics_by_location(self, filter_type='daily',
                                   region_id=False, area_id=False):
        """
        Get total milk quantity grouped by chilling center within a given region or area.
        """
        today = fields.Date.today()
        collection_domain = [('state', '!=', 'cancel')]

        if area_id:
            collection_domain.append(('area_id', '=', int(area_id)))
        elif region_id:
            collection_domain.append(('region_id', '=', int(region_id)))

        if filter_type == 'daily':
            collection_domain.append(('date', '=', today))
        elif filter_type == 'weekly':
            start_date = today - timedelta(days=6)
            collection_domain += [('date', '>=', start_date), ('date', '<=', today)]
        elif filter_type == 'monthly':
            start_date = today.replace(day=1)
            collection_domain += [('date', '>=', start_date), ('date', '<=', today)]
        elif filter_type == 'yearly':
            start_date = today.replace(month=1, day=1)
            collection_domain += [('date', '>=', start_date), ('date', '<=', today)]

        collections = self.env['milk.collection'].sudo().search(collection_domain)
        if not collections:
            return {'labels': [], 'quantities': []}

        lines = self.env['milk.collection.line'].sudo().search([
            ('milk_collection_id', 'in', collections.ids)
        ])

        lines_by_collection = {}
        for line in lines:
            lines_by_collection.setdefault(line.milk_collection_id.id, 0.0)
            lines_by_collection[line.milk_collection_id.id] += line.quantity

        cc_quantities = {}
        for col in collections:
            cc_name = col.chilling_center_id.name
            cc_quantities[cc_name] = cc_quantities.get(cc_name, 0.0) + lines_by_collection.get(col.id, 0.0)

        return {
            'labels': list(cc_quantities.keys()),
            'quantities': list(cc_quantities.values())
        }
