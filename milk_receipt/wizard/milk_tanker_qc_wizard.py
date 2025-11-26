import io
import base64
import xlsxwriter
from odoo import models, fields, api
from odoo.addons.test_convert.tests.test_env import record


class MilkTankerQCWizard(models.TransientModel):
    _name = 'milk.tanker.qc.wizard'
    _description = 'Milk Tanker QC & Quantity Report'

    start_date = fields.Date(string="Start Date")
    end_date = fields.Date(string="End Date")
    fact_qc_ids = fields.Many2many('milk.challan.factory.qc', string="Factory QC")
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)

    def get_report_data(self):
        self.ensure_one()
        domain = []
        if self.start_date and self.end_date:
            domain.extend([('date', '>=', self.start_date), ('date', '<=', self.end_date)])

        if self.fact_qc_ids:
            domain.append(('id', 'in', self.fact_qc_ids.ids))

        return self.env['milk.challan.factory.qc'].search(domain)

    def print_xl(self):
        """Generate the XLSX report and return it."""
        records = self.get_report_data()
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Milk Tanker QC & Quantity Report')

        self.generate_xlsx_report(records, sheet, workbook)
        workbook.close()
        output.seek(0)

        attachment_id = self.env['ir.attachment'].sudo().create({
            'name': f"Milk_Tanker_QC_Quantity_Report_{fields.Date.today()}.xlsx",
            'datas': base64.encodebytes(output.getvalue())
        })

        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment_id.id}",
            "target": "download",
        }

    def set_column_widths(self, sheet):
        """Set column widths for the report."""
        sheet.set_column('A:A', 8)  # SL No
        sheet.set_column('B:B', 15)  # Name of Area
        sheet.set_column('C:C', 12)  # Tanker No
        sheet.set_column('D:D', 8)  # Chember
        sheet.set_column('E:E', 15)  # Name of Center
        sheet.set_column('F:F', 12)  # Milk Volume as per Chilling
        sheet.set_column('G:G', 15)  # Factory Rec. & Net Dist.(Ltr)
        sheet.set_column('H:H', 12)  # Fat % According to Chilling
        sheet.set_column('I:I', 15)  # Total Fat According to CC
        sheet.set_column('J:J', 12)  # Total Fat
        sheet.set_column('K:K', 20)  # Will be Fat % Distribution Factory
        sheet.set_column('L:L', 15)  # CLR According to Chilling
        sheet.set_column('M:M', 15)  # Total CLR According to CC
        sheet.set_column('N:N', 12)  # Total
        sheet.set_column('O:O', 12)  # Fac.Total Kg
        sheet.set_column('P:P', 10)  # Diffe Clr
        sheet.set_column('Q:Q', 8)  # Clr
        sheet.set_column('R:R', 8)  # Clr
        sheet.set_column('S:S', 20)  # Will be CLR Distribution Factory
        sheet.set_column('T:T', 10)  # (empty)
        sheet.set_column('U:U', 18)  # Avg.CLR as per Chilling
        sheet.set_column('V:V', 18)  # Avg.CLR as per Factory
        sheet.set_column('W:W', 20)  # Chember wise Milk Qty. as per Chilling
        sheet.set_column('X:X', 18)  # Fat% Avg. as per Chilling
        sheet.set_column('Y:Y', 18)  # Fat% Avg. as per Factory
        sheet.set_column('Z:Z', 12)  # Total Fat
        sheet.set_column('AA:AA', 12)  # Diffe Fat
        sheet.set_column('AB:AB', 10)  # (empty)
        sheet.set_column('AC:AC', 12)  # Actual Fat
        sheet.set_column('AD:AD', 20)  # Will be Fat % Distribution
        sheet.set_column('AE:AE', 10)  # (empty)
        sheet.set_column('AF:AF', 12)  # Fat% Differ
        sheet.set_column('AG:AG', 20)  # Total Chilling Center Qty
        sheet.set_column('AH:AH', 20)  # Total Factory Received Qty.
        sheet.set_column('AI:AI', 15)  # Variation Qty
        sheet.set_column('AJ:AJ', 10)  # Diff.%
        sheet.set_column('AK:AK', 12)  # CC Diff.
        sheet.set_column('AL:AL', 8)  # CLR
        sheet.set_column('AM:AM', 8)  # CLR
        sheet.set_column('AN:AN', 8)  # CLR
        sheet.set_column('AO:AO', 10)  # Total
        sheet.set_column('AP:AP', 8)  # Fat
        sheet.set_column('AQ:AQ', 8)  # Fat
        sheet.set_column('AR:AR', 10)  # Total
        sheet.set_column('AS:AS', 12)  # Remarks
        sheet.set_column('AT:AT', 5)  # (empty)
        sheet.set_column('AU:AU', 15)  # (empty)

    def generate_xlsx_report(self, records, sheet, workbook):
        """Tanker wise Challan Fat, CLR, qty calculation Status Report (no Excel formulas)."""

        # --- Define formats ---
        header_format = workbook.add_format({
            'bold': True, 'font_size': 14, 'align': 'center', 'valign': 'vcenter', 'bg_color': '#D3D3D3'
        })
        title_format = workbook.add_format({
            'bold': True, 'font_size': 12, 'align': 'center', 'valign': 'vcenter'
        })
        subheader_format = workbook.add_format({
            'bold': True, 'font_size': 10, 'align': 'center', 'valign': 'vcenter', 'bg_color': '#E6E6E6'
        })
        cell_format = workbook.add_format({'font_size': 9, 'align': 'center'})
        number_format = workbook.add_format({'font_size': 9, 'align': 'center', 'num_format': '0.00'})

        # --- Set column widths (A:AU) ---
        self.set_column_widths(sheet)

        # --- Main headers ---
        sheet.merge_range('A1:AU1', 'BRAC Dairy and Food project', header_format)
        sheet.merge_range('A2:AU2', 'Tanker wise Challan Fat,CLR & Qty. Calculation Status', header_format)
        sheet.merge_range('A3:AU3', f'Month : {fields.Date.today().strftime("%B-%Y")}', title_format)
        sheet.merge_range('AD3:AF3', f'Date : {fields.Date.today().strftime("%d.%m.%y")}', title_format)

        # --- Column headers ---
        headers = [
            'SL No', 'Name of Area', 'Tanker No', 'Chember', 'Name of Center',
            'Milk Voloum as per Chilling', 'Factory Rec.& Net Dist.(Ltr)',
            'Fat % Acording to Chilling', 'Total Fat Acording to CC', 'Tatal Fat',
            'Will be Fat % Distribution Factory', 'CLR Acording to Chilling',
            'Total CLR Acording to CC', 'Total', 'Fac.Total Kg', 'Diffe Clr',
            'Clr', 'Clr', 'Will be CLR Distribution Factory', '',
            'Avg.CLR as per Chilling', 'Avg.CLR as per Factory',
            'Chember wise Milk Qty. as per Chilling', 'Fat% Avg . as per Chilling',
            'Fat% Avg. as per Factory', 'Total Fat', 'Diffe Fat', '',
            'Actual Fat', 'Will be Fat % Distribution', '', 'Fat% Differ',
            'Total Chilling Center Qty', 'Total Factory Received Qty.',
            'Variation Qty', 'Diff.%', 'CC Diff.', 'CLR', 'CLR', 'CLR',
            'Total', 'Fat', 'Fat', 'Total', 'Remarks', '', ''
        ]
        for col, header in enumerate(headers):
            sheet.write(3, col, header, subheader_format)

        # --- Group records by area and process ---
        row = 4
        sl_no = 1
        areas_data = {}
        for record in records:
            area_name = record.area_id.name or 'Unknown Area'
            areas_data.setdefault(area_name, []).append(record)

        for area_name, area_records in areas_data.items():
            # group by chamber within area
            chambers_data = {'fc': [], 'mc': [], 'rc': []}
            for record in area_records:
                chambers_data.setdefault(record.chamber, []).append(record)

            # write area header row
            sheet.write(row, 0, sl_no, cell_format)
            sheet.write(row, 1, area_name, cell_format)

            # process each chamber and advance row accordingly
            for chamber_key in ('fc', 'mc', 'rc'):
                chamber_records = chambers_data.get(chamber_key, [])
                if chamber_records:
                    row = self._write_chamber_data_no_formula(
                        sheet, row, chamber_key.upper(), chamber_records, area_name, workbook)
                    # row += 2  # spacing after chamber
            # write summary rows for the area (uses chamber data directly)
            # self._write_summary_rows_no_formula(sheet, row, chambers_data, area_name, workbook)
            # row += 5
            sl_no += 1

    def _write_chamber_data_no_formula(self, sheet, start_row, chamber_type, records, area_name, workbook):
        """Write data for a specific chamber type using direct Python calculations (no formulas)."""
        cell_format = workbook.add_format({'font_size': 9, 'align': 'center'})
        number_format = workbook.add_format({'font_size': 9, 'align': 'center', 'num_format': '0.00'})

        row = start_row

        # Precompute chamber totals
        total_qty = sum((r.milk_vol or 0) for r in records)
        total_fat = sum((r.milk_vol or 0) * (r.fat_cc_percent or 0) / 100 for r in records)
        total_clr = sum((r.milk_vol or 0) * (r.clr_cc or 0) for r in records)

        for i, record in enumerate(records):
            milk_vol = record.milk_vol or 0
            fat_cc_pct = record.fat_cc_percent or 0
            clr_cc_val = record.clr_cc or 0
            adj_fat_pct = record.adjusted_fat_percentage or 0
            adj_clr_pct = record.adjusted_clr_percentage or 0


            """Note: All calculation keeps here"""
            # I: Total Fat According to CC = milk_vol * fat%
            total_fat_cc = milk_vol * fat_cc_pct / 100
            # M: Total CLR According to CC = milk_vol * clr_cc
            total_clr_cc = milk_vol * clr_cc_val
            # U/V: Avg.CLR as per Chilling / Factory (example: average clr value)
            avg_clr_chilling = (total_clr / total_qty) if total_qty else 0
            avg_clr_factory = avg_clr_chilling  # placeholder, replace if you have other logic
            # X: Fat% Avg as per Chilling
            avg_fat_chilling = (total_fat / total_qty) if total_qty else 0
            # Z: Total Fat (chamber) = total_qty * adj_fat_pct/100
            total_fat_by_factory = total_qty * adj_fat_pct / 100
            # AD: Will be Fat % Distribution (actual fat/ Milk Voloum as per chilling%)
            fat_distribution = (adj_fat_pct / (milk_vol / 100)) if adj_fat_pct else 0
            # AA: Diffe Fat = total_fat - total_fat_by_factory
            diff_fat = total_fat - total_fat_by_factory
            # AF: Fat% Differ (same as diff fat over total_qty expressed as %)
            fat_percent_diff = ((total_fat - total_fat_by_factory) / total_qty * 100) if total_qty else 0
            # AH: Total Factory Received Qty. (mirror of sum factory_rec across chamber)
            total_factory_rec = sum(((r.milk_vol or 0) - (record.challan_id.factory_qty_ltr or 0)) for r in records)
            # AI: Variation Qty = factory_rec - total_qty
            variation_qty = total_qty - total_factory_rec
            # AJ: Diff.% (variation / total_qty * 100)
            diff_pct = (variation_qty / total_qty * 100) if total_qty else 0
            ak_value = (milk_vol * diff_pct) or 0  # use 0 if not present
            # G: Factory Rec. & Net Dist. (milk_vol - ak_value)
            factory_rec = milk_vol - ak_value
            # O
            fat_total_kg = (total_qty * adj_clr_pct)
            # P
            diff_clr = total_clr - fat_total_kg
            #Q
            q_clr = diff_clr * total_clr_cc / total_clr
            # R
            r_clr = total_clr_cc - q_clr
            ab_diff = diff_fat * total_clr / total_fat
            ac_diff = total_clr - ab_diff
            ad_fat = ac_diff / milk_vol
            ae_value = milk_vol * (ad_fat / 100)
            af_diff = adj_fat_pct - avg_fat_chilling
            """END calculation"""

            # Chamber label (only on first record row)
            if i == 0:
                sheet.write(row, 3, chamber_type, cell_format)

            # Center name
            center_name = getattr(record.chilling_center_id, 'name', '') or 'Unknown Center'
            sheet.write(row, 4, center_name, cell_format)

            # F: Milk Volume as per Chilling
            sheet.write(row, 5, milk_vol, number_format)

            # G: Factory Rec. & Net Dist. (milk_vol - ak_value)
            sheet.write(row, 6, factory_rec, number_format)

            # H: Fat % According to Chilling
            sheet.write(row, 7, fat_cc_pct, number_format)

            # I: Total Fat According to CC = milk_vol * fat%
            sheet.write(row, 8, total_fat_cc, number_format)

            # J: Total Fat (chamber total) - only write on first row
            if i == 0:
                sheet.write(row, 9, total_fat, number_format)

            # K: Will be Fat % Distribution Factory
            sheet.write(row, 10, fat_distribution, number_format)

            # L: CLR According to Chilling
            sheet.write(row, 11, clr_cc_val, number_format)

            # M: Total CLR According to CC = milk_vol * clr_cc
            sheet.write(row, 12, total_clr_cc, number_format)

            # N: Total CLR for chamber (only on first row)
            if i == 0:
                sheet.write(row, 13, total_clr, number_format)

            # O: Fac.Total Kg (Chamber wise Milk Qty*Factory average clr value)
            sheet.write(row, 14, fat_total_kg, number_format)

            # P: Diffe Clr (example: total_clr_cc - adjusted clr)
            sheet.write(row, 15, diff_clr, number_format)

            # Q, R: Clr related columns
            sheet.write(row, 16, q_clr, number_format)
            # R: Clr related columns
            sheet.write(row, 17, r_clr, number_format)

            # S: Will be CLR Distribution Factory (example placeholder)
            sheet.write(row, 18, r_clr/milk_vol, number_format)

            # T: Columns T reserved (index 19)
            sheet.write(row, 19, total_clr/total_qty, cell_format)

            # For first row of chamber we write aggregated averages and totals (columns U - Z and beyond)
            if i == 0:
                # U: Avg.CLR as per Chilling
                sheet.write(row, 20, total_clr/total_qty, number_format)
                # V: Avg.CLR as per Factory (example: average clr value)
                sheet.write(row, 21, avg_clr_factory, number_format)

                # W: Chamber wise Milk Qty
                sheet.write(row, 22, milk_vol, number_format)

                # X: Fat% Avg as per Chilling
                sheet.write(row, 23, avg_fat_chilling, number_format)

                # Y: Fat% Avg as per Factory (adjusted)
                sheet.write(row, 24, adj_fat_pct, number_format)

                # Z: Total Fat (chamber) = total_qty * adj_fat_pct/100
                sheet.write(row, 25, total_fat_by_factory, number_format)

                # AA: Diffe Fat = total_fat - total_fat_by_factory
                sheet.write(row, 26, diff_fat, number_format)

                # AB: empty placeholder
                sheet.write(row, 27, ab_diff, cell_format)

                # AC: Actual Fat (we'll write adjusted fat % as placeholder)
                sheet.write(row, 28, ac_diff, number_format)

                # AD: Will be Fat % Distribution (actual fat/ Milk Voloum as per chilling%)
                sheet.write(row, 29, ad_fat, number_format)

                # AE: empty placeholder
                sheet.write(row, 30, ae_value, cell_format)

                # AF: Fat% Differ (same as diff fat over total_qty expressed as %)
                sheet.write(row, 31, af_diff, number_format)

                # AG: Total Chilling Center Qty (mirror of chamber qty)
                sheet.write(row, 32, total_qty, number_format)

                # AH: Total Factory Received Qty. (mirror of sum factory_rec across chamber)
                sheet.write(row, 33, total_factory_rec, number_format)

                # AI: Variation Qty = factory_rec - total_qty
                sheet.write(row, 34, variation_qty, number_format)

                # AJ: Diff.% (variation / total_qty * 100)
                sheet.write(row, 35, diff_pct, number_format)

                # AK: CC Diff. (example placeholder: total_clr_cc for the first line)
                sheet.write(row, 36, total_clr_cc, number_format)

                # AL/AM/AN: CLR columns placeholders
                sheet.write(row, 37, clr_cc_val, number_format)
                sheet.write(row, 38, clr_cc_val, number_format)
                sheet.write(row, 39, clr_cc_val, number_format)

                # AO: Total (mirror total_clr_cc)
                sheet.write(row, 40, total_clr_cc, number_format)

                # AP/AQ: Fat columns: use total_fat_cc as example
                sheet.write(row, 41, total_fat_cc, number_format)
                sheet.write(row, 42, total_fat_cc, number_format)

                # AR: Total (mirror of chamber total fat)
                sheet.write(row, 43, total_fat, number_format)

                # AS/AT/AU: Remarks and empty columns
                sheet.write(row, 44, '', cell_format)
                sheet.write(row, 45, '', cell_format)
                sheet.write(row, 46, '', cell_format)

            row += 1
        return row

    def _write_summary_rows_no_formula(self, sheet, start_row, chambers_data, area_name, workbook):
        """Write summary rows for the area using direct calculations (no formulas).
        This writes four summary rows starting at `start_row`:
          0: FC+RC Avg, 1: FC+MC Avg, 2: MC+RC Avg, 3: Grand Total
        """
        number_format = workbook.add_format({'font_size': 9, 'align': 'center', 'num_format': '0.00'})
        cell_format = workbook.add_format({'font_size': 9, 'align': 'center'})

        # Helper to compute aggregated metrics for a list of records
        def agg_metrics(records):
            qty = sum((r.milk_vol or 0) for r in records)
            fat = sum((r.milk_vol or 0) * (r.fat_cc_percent or 0) / 100 for r in records)
            clr_total = sum((r.milk_vol or 0) * (r.clr_cc or 0) for r in records)
            factory_rec = sum(((r.milk_vol or 0) - (getattr(r, 'ak_value', 0) or 0)) for r in records)
            avg_fat_pct = (fat / qty) if qty else 0
            avg_clr = (clr_total / qty) if qty else 0
            return {
                'qty': qty, 'fat': fat, 'clr_total': clr_total,
                'factory_rec': factory_rec, 'avg_fat_pct': avg_fat_pct, 'avg_clr': avg_clr
            }

        fc = agg_metrics(chambers_data.get('fc', []))
        mc = agg_metrics(chambers_data.get('mc', []))
        rc = agg_metrics(chambers_data.get('rc', []))

        # Row 0: FC + RC avg (we average the avg_fat_pct and avg_clr)
        fc_rc_qty = fc['qty'] + rc['qty']
        fc_rc_avg_fat = ((fc['avg_fat_pct'] + rc['avg_fat_pct']) / 2) if (
                    chambers_data.get('fc') and chambers_data.get('rc')) else (fc['avg_fat_pct'] or rc['avg_fat_pct'])
        fc_rc_avg_clr = ((fc['avg_clr'] + rc['avg_clr']) / 2) if (
                    chambers_data.get('fc') and chambers_data.get('rc')) else (fc['avg_clr'] or rc['avg_clr'])
        sheet.write(start_row, 4, 'FC + RC Avg', cell_format)
        sheet.write(start_row, 5, fc_rc_qty, number_format)  # F
        sheet.write(start_row, 6, fc['factory_rec'] + rc['factory_rec'], number_format)  # G
        sheet.write(start_row, 7, fc_rc_avg_fat, number_format)  # H

        # Row 1: FC + MC avg
        fc_mc_qty = fc['qty'] + mc['qty']
        fc_mc_avg_fat = ((fc['avg_fat_pct'] + mc['avg_fat_pct']) / 2) if (
                    chambers_data.get('fc') and chambers_data.get('mc')) else (fc['avg_fat_pct'] or mc['avg_fat_pct'])
        fc_mc_avg_clr = ((fc['avg_clr'] + mc['avg_clr']) / 2) if (
                    chambers_data.get('fc') and chambers_data.get('mc')) else (fc['avg_clr'] or mc['avg_clr'])
        sheet.write(start_row + 1, 4, 'FC + MC Avg', cell_format)
        sheet.write(start_row + 1, 5, fc_mc_qty, number_format)
        sheet.write(start_row + 1, 6, fc['factory_rec'] + mc['factory_rec'], number_format)
        sheet.write(start_row + 1, 7, fc_mc_avg_fat, number_format)

        # Row 2: MC + RC avg
        mc_rc_qty = mc['qty'] + rc['qty']
        mc_rc_avg_fat = ((mc['avg_fat_pct'] + rc['avg_fat_pct']) / 2) if (
                    chambers_data.get('mc') and chambers_data.get('rc')) else (mc['avg_fat_pct'] or rc['avg_fat_pct'])
        mc_rc_avg_clr = ((mc['avg_clr'] + rc['avg_clr']) / 2) if (
                    chambers_data.get('mc') and chambers_data.get('rc')) else (mc['avg_clr'] or rc['avg_clr'])
        sheet.write(start_row + 2, 4, 'MC + RC Avg', cell_format)
        sheet.write(start_row + 2, 5, mc_rc_qty, number_format)
        sheet.write(start_row + 2, 6, mc['factory_rec'] + rc['factory_rec'], number_format)
        sheet.write(start_row + 2, 7, mc_rc_avg_fat, number_format)

        # Row 3: Grand Total across FC, MC, RC
        grand_qty = fc['qty'] + mc['qty'] + rc['qty']
        grand_factory_rec = fc['factory_rec'] + mc['factory_rec'] + rc['factory_rec']
        grand_fat = fc['fat'] + mc['fat'] + rc['fat']
        grand_clr_total = fc['clr_total'] + mc['clr_total'] + rc['clr_total']
        sheet.write(start_row + 3, 4, 'Grand Total', cell_format)
        sheet.write(start_row + 3, 5, grand_qty, number_format)  # F
        sheet.write(start_row + 3, 6, grand_factory_rec, number_format)  # G
        sheet.write(start_row + 3, 22, (fc.get('qty', 0) + mc.get('qty', 0) + rc.get('qty', 0)), number_format)  # W
        sheet.write(start_row + 3, 33, (fc.get('factory_rec', 0) + mc.get('factory_rec', 0) + rc.get('factory_rec', 0)),
                    number_format)  # AH
        sheet.write(start_row + 3, 34, (fc.get('qty', 0) + mc.get('qty', 0) + rc.get('qty', 0)),
                    number_format)  # AI placeholder

        # You can expand the grand total row with additional aggregated columns if needed:
        # e.g., grand average fat%:
        grand_avg_fat_pct = (grand_fat / grand_qty) if grand_qty else 0
        sheet.write(start_row + 3, 23, grand_avg_fat_pct, number_format)  # X or appropriate column

        # leave two blank rows after summaries (the caller expects +5 rows)
        sheet.write(start_row + 4, 0, '', cell_format)

