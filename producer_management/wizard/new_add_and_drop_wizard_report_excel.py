from odoo import models, fields, _
from odoo.exceptions import UserError
import io, base64, xlsxwriter


class NewAddAndDropoutReportWizard(models.TransientModel):
    _name = 'new.add.and.dropout.report.wizard.excel'
    _description = "New Add and Dropout Report Wizard"

    from_date = fields.Date(string="From Date", required=True)
    to_date = fields.Date(string="To Date", required=True)
    region_ids = fields.Many2many('region.region', string="Regions")
    area_ids = fields.Many2many('area.area', string="Areas")
    chilling_center_ids = fields.Many2many(
        'res.company',
        string="Chilling Centers",
        domain="[('is_chilling_center', '=', True)]"
    )

    def action_export_excel(self):
        if not self.from_date or not self.to_date:
            raise UserError(_("Please select From Date and To Date."))

        # new_domain = [
        #     ('registration_date', '>=', self.from_date),
        #     ('registration_date', '<=', self.to_date),
        #     # ('state', '=', 'approved'),
        #     # ('partner_id.active_status', '=', 'active'),
        # ]
        # if self.region_ids:
        #     new_domain.append(('region_id', 'in', self.region_ids.ids))
        # if self.area_ids:
        #     new_domain.append(('area_id', 'in', self.area_ids.ids))
        # if self.chilling_center_ids:
        #     new_domain.append(('company_id', 'in', self.chilling_center_ids.ids))
        #
        # new_producers = self.env['producer.registration'].sudo().search(new_domain)
        #
        # # Data dictionary
        # data = {}
        #
        # for rec in new_producers:
        #     region = rec.region_id.name or "Region"
        #     area = rec.area_id.name or "Area"
        #     cc = rec.company_id.name or "CC"
        #     cc_code = rec.company_id.cc_code or ""
        #
        #     data.setdefault(region, {})
        #     data[region].setdefault(area, {})
        #     data[region][area].setdefault(cc, {
        #         'cc_code': cc_code,
        #         'new_farmer': 0,
        #         'new_society': 0,
        #         'drop_farmer': 0,
        #         'drop_society': 0,
        #         'reopen_farmer': 0,
        #         'reopen_society': 0,
        #         'male': 0,
        #         'female': 0,
        #         'total_farmer': 0,
        #         'total_society': 0,
        #     })
        #
        #     info = data[region][area][cc]
        #
        #     # Count new farmers/society within registration date range
        #     if rec.producer_type == 'farmer':
        #         info['new_farmer'] += 1
        #         info['total_farmer'] += 1
        #     elif rec.producer_type == 'society':
        #         info['new_society'] += 1
        #         info['total_society'] += 1
        #
        #     # Gender count
        #     if rec.gender == 'male':
        #         info['male'] += 1
        #     elif rec.gender == 'female':
        #         info['female'] += 1

        # Prepare data structure
        data = {}

        # ===== NEW ADD (Farmer & Society) =====
        partner_domain = [
            ('registration_date', '>=', self.from_date),
            ('registration_date', '<=', self.to_date),
            ('active_status', '=', 'active'),
        ]
        if self.chilling_center_ids:
            partner_domain.append(('company_id', 'in', self.chilling_center_ids.ids))
        if self.region_ids:
            partner_domain.append(('region_id', 'in', self.region_ids.ids))
        if self.area_ids:
            partner_domain.append(('area_id', 'in', self.area_ids.ids))

        partners = self.env['res.partner'].sudo().search(partner_domain)

        for partner in partners:
            region = partner.region_id.name or "Region"
            area = partner.area_id.name or "Area"
            cc = partner.company_id.name or "CC"
            cc_code = partner.company_id.cc_code or ""

            data.setdefault(region, {})
            data[region].setdefault(area, {})
            data[region][area].setdefault(cc, {
                'cc_code': cc_code,
                'new_farmer': 0,
                'new_society': 0,
                'drop_farmer': 0,
                'drop_society': 0,
                'reopen_farmer': 0,
                'reopen_society': 0,
                'male': 0,
                'female': 0,
                'total_farmer': 0,
                'total_society': 0,
            })

            info = data[region][area][cc]

            # --- Farmer or Society Count ---
            if partner.is_farmer:
                info['new_farmer'] += 1
                info['total_farmer'] += 1
            elif partner.is_society_manager:
                info['new_society'] += 1
                info['total_society'] += 1

            # --- Gender Count ---
            if partner.gender == 'male':
                info['male'] += 1
            elif partner.gender == 'female':
                info['female'] += 1

        status_domain = [
            ('state', '=', 'approved'),
            ('effective_date', '>=', self.from_date),
            ('effective_date', '<=', self.to_date),
        ]
        if self.chilling_center_ids:
            status_domain.append(('company_id', 'in', self.chilling_center_ids.ids))

        status_changes = self.env['producer.status.change'].sudo().search(status_domain)

        for sc in status_changes:
            partner = sc.producer_id
            if not partner:
                continue

            region = partner.region_id.name or "Region"
            area = partner.area_id.name or "Area"
            cc = sc.company_id.name or "CC"
            cc_code = sc.company_id.cc_code or ""

            producer_type = 'farmer'
            if partner.is_society_manager:
                producer_type = 'society'

            data.setdefault(region, {})
            data[region].setdefault(area, {})
            data[region][area].setdefault(cc, {
                'cc_code': cc_code,
                'new_farmer': 0,
                'new_society': 0,
                'drop_farmer': 0,
                'drop_society': 0,
                'reopen_farmer': 0,
                'reopen_society': 0,
                'male': 0,
                'female': 0,
                'total_farmer': 0,
                'total_society': 0,
            })

            info = data[region][area][cc]

            # Dropout and reopen handling
            if sc.operation_type == 'deactivate':
                if producer_type == 'farmer':
                    info['drop_farmer'] += 1
                else:
                    info['drop_society'] += 1
            elif sc.operation_type == 'activate':
                if producer_type == 'farmer':
                    info['reopen_farmer'] += 1
                else:
                    info['reopen_society'] += 1

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet("New Add & Dropout Report")

        header_format = workbook.add_format({
            'bold': True, 'bg_color': '#D3D3D3', 'border': 1,
            'align': 'center', 'valign': 'vcenter'
        })
        text_format = workbook.add_format({'border': 1, 'align': 'left', 'valign': 'vcenter'})
        num_format = workbook.add_format({'border': 1, 'align': 'center', 'valign': 'vcenter'})
        total_format = workbook.add_format({'border': 1, 'align': 'center', 'bold': True, 'bg_color': '#EFEFEF'})
        merge_title = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter', 'font_size': 14})
        group_header_format = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'bold': True})

        sheet.set_column('A:R', 15)

        head_office = self.env['res.company'].sudo().search([('is_head_office', '=', True)], limit=1)
        if not head_office:
            raise UserError("No Head Office company found!")

        sheet.merge_range("A1:R1", head_office.name or "", group_header_format)
        address_parts = [
            head_office.street or "",
            head_office.street2 or "",
            head_office.city or "",
            head_office.state_id.name or ""
        ]
        address = ", ".join([p for p in address_parts if p])
        sheet.merge_range("A2:R2", address or "", group_header_format)
        sheet.merge_range('A3:R3', f'New Add and Dropout Producer Report ({self.from_date} to {self.to_date})', merge_title)

        row = 4
        headers = [
            "Sl No", "Chilling Center", "CC Code",
            "New Add (Farmer)", "New Add (Society)", "Total",
            "Drop Out (Farmer)", "Drop Out (Society)", "Total",
            "Re-Open (Farmer)", "Re-Open (Society)", "Total",
            "Gender Wise (Male)", "Gender Wise (Female)", "Total",
            "Total (Farmer)", "Total (Society)", "Total"
        ]
        for col, h in enumerate(headers):
            sheet.write(row, col, h, header_format)

        sl_no = 1
        row += 1

        for region, areas in data.items():
            sheet.write(row, 0, f"Region: {region}", header_format)
            row += 1
            region_totals = {k: 0 for k in next(iter(next(iter(areas.values())).values())).keys() if k != 'cc_code'}

            for area, ccs in areas.items():
                sheet.write(row, 0, f"Area: {area}", text_format)
                row += 1
                area_totals = {k: 0 for k in next(iter(ccs.values())).keys() if k != 'cc_code'}

                for cc_name, info in ccs.items():
                    total_new = info['new_farmer'] + info['new_society']
                    total_drop = info['drop_farmer'] + info['drop_society']
                    total_reopen = info['reopen_farmer'] + info['reopen_society']
                    total_gender = info['male'] + info['female']
                    total_producer = info['total_farmer'] + info['total_society']

                    sheet.write(row, 0, sl_no, num_format)
                    sheet.write(row, 1, cc_name, text_format)
                    sheet.write(row, 2, info['cc_code'], text_format)
                    sheet.write(row, 3, info['new_farmer'], num_format)
                    sheet.write(row, 4, info['new_society'], num_format)
                    sheet.write(row, 5, total_new, num_format)
                    sheet.write(row, 6, info['drop_farmer'], num_format)
                    sheet.write(row, 7, info['drop_society'], num_format)
                    sheet.write(row, 8, total_drop, num_format)
                    sheet.write(row, 9, info['reopen_farmer'], num_format)
                    sheet.write(row, 10, info['reopen_society'], num_format)
                    sheet.write(row, 11, total_reopen, num_format)
                    sheet.write(row, 12, info['male'], num_format)
                    sheet.write(row, 13, info['female'], num_format)
                    sheet.write(row, 14, total_gender, num_format)
                    sheet.write(row, 15, info['total_farmer'], num_format)
                    sheet.write(row, 16, info['total_society'], num_format)
                    sheet.write(row, 17, total_producer, num_format)

                    for k in area_totals.keys():
                        area_totals[k] += info.get(k, 0)
                        region_totals[k] += info.get(k, 0)

                    row += 1
                    sl_no += 1

                # Area totals
                sheet.write(row, 0, f"Total for {area}", total_format)
                sheet.write(row, 3, area_totals['new_farmer'], total_format)
                sheet.write(row, 4, area_totals['new_society'], total_format)
                sheet.write(row, 5, area_totals['new_farmer'] + area_totals['new_society'], total_format)
                sheet.write(row, 6, area_totals['drop_farmer'], total_format)
                sheet.write(row, 7, area_totals['drop_society'], total_format)
                sheet.write(row, 8, area_totals['drop_farmer'] + area_totals['drop_society'], total_format)
                sheet.write(row, 9, area_totals['reopen_farmer'], total_format)
                sheet.write(row, 10, area_totals['reopen_society'], total_format)
                sheet.write(row, 11, area_totals['reopen_farmer'] + area_totals['reopen_society'], total_format)
                sheet.write(row, 12, area_totals['male'], total_format)
                sheet.write(row, 13, area_totals['female'], total_format)
                sheet.write(row, 14, area_totals['male'] + area_totals['female'], total_format)
                sheet.write(row, 15, area_totals['total_farmer'], total_format)
                sheet.write(row, 16, area_totals['total_society'], total_format)
                sheet.write(row, 17, area_totals['total_farmer'] + area_totals['total_society'], total_format)
                row += 2

            # Region totals
            sheet.write(row, 0, f"Total for {region}", total_format)
            sheet.write(row, 3, region_totals['new_farmer'], total_format)
            sheet.write(row, 4, region_totals['new_society'], total_format)
            sheet.write(row, 5, region_totals['new_farmer'] + region_totals['new_society'], total_format)
            sheet.write(row, 6, region_totals['drop_farmer'], total_format)
            sheet.write(row, 7, region_totals['drop_society'], total_format)
            sheet.write(row, 8, region_totals['drop_farmer'] + region_totals['drop_society'], total_format)
            sheet.write(row, 9, region_totals['reopen_farmer'], total_format)
            sheet.write(row, 10, region_totals['reopen_society'], total_format)
            sheet.write(row, 11, region_totals['reopen_farmer'] + region_totals['reopen_society'], total_format)
            sheet.write(row, 12, region_totals['male'], total_format)
            sheet.write(row, 13, region_totals['female'], total_format)
            sheet.write(row, 14, region_totals['male'] + region_totals['female'], total_format)
            sheet.write(row, 15, region_totals['total_farmer'], total_format)
            sheet.write(row, 16, region_totals['total_society'], total_format)
            sheet.write(row, 17, region_totals['total_farmer'] + region_totals['total_society'], total_format)
            row += 3

        workbook.close()
        output.seek(0)
        file_data = base64.b64encode(output.read())

        attachment = self.env['ir.attachment'].create({
            'name': f'NewAddAndDropout_{self.from_date}_{self.to_date}.xlsx',
            'type': 'binary',
            'datas': file_data,
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }
