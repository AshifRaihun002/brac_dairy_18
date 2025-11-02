import io
import base64
import xlsxwriter
from odoo import api, fields, models, _
from odoo.exceptions import UserError
from datetime import datetime

class MilkCleaning(models.Model):
    _name = 'milk.cleaning'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Milk Cleaning'
    _order = 'date desc'

    name = fields.Char(string='Milk Cleaning Reference', readonly=True, copy=False, required=True, default='New')
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today, tracking=True)
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center", required=True, tracking=True,
                                         domain="[('is_chilling_center', '=', True)]", default=lambda self: self.env.company.id)
    warehouse_id = fields.Many2one('stock.warehouse', string="Collection Point", required=True, tracking=True)
    cip_start_time = fields.Datetime(string="CIP Start Time", tracking=True)
    seventy_five_hot_water = fields.Boolean(string="75c Hot Water", tracking=True, default=True)
    three_su_one_twenty = fields.Boolean(string="3% SU-120", tracking=True, default=True)
    seventy_eighty_hot_water = fields.Boolean(string="70-80c Hot Water", tracking=True, default=True)
    normal_water = fields.Boolean(string="Normal Water (10-20)", tracking=True, default=True)
    cip_end_time = fields.Datetime(string="CIP End Time", tracking=True)
    total_time = fields.Float(string="Total Time (Hour)", compute='_compute_total_time', store=True)
    worker_health = fields.Boolean(string="Worker Health", tracking=True, default=True)
    dress = fields.Boolean(string="Dress", tracking=True, default=True)
    nail = fields.Boolean(string="Nail", tracking=True, default=True)
    hair = fields.Boolean(string="Hair", tracking=True, default=True)
    appron = fields.Boolean(string="Appron", tracking=True, default=True)
    hair_cap = fields.Boolean(string="Hair Cap", tracking=True, default=True)
    mask = fields.Boolean(string="Mask", tracking=True, default=True)
    gamboot = fields.Boolean(string="Gamboot", tracking=True, default=True)
    lacto_meter = fields.Boolean(string="Lacto Meter", tracking=True, default=True)
    cylinder = fields.Boolean(string="Cylinder", tracking=True, default=True)
    pipette = fields.Boolean(string="Pipette", tracking=True, default=True)
    test_tube = fields.Boolean(string="Test Tube", tracking=True, default=True)
    test_tube_rack = fields.Boolean(string="Test Tube Rack", tracking=True, default=True)
    beutaro_meter = fields.Boolean(string="Beutaro Meter", tracking=True, default=True)
    beutaro_meter_rack = fields.Boolean(string="Beutaro Meter Rack", tracking=True, default=True)
    lab_table = fields.Boolean(string="Lab Table", tracking=True, default=True)
    milk_can = fields.Boolean(string="Milk Can", tracking=True, default=True)
    chakni_kapor = fields.Boolean(string="Chakni Kapor", tracking=True, default=True)
    milk_receive_tank = fields.Boolean(string="Milk Receive Tank", tracking=True, default=True)
    delivery_pipe = fields.Boolean(string="Delivery Pipe", tracking=True, default=True)
    delivery_pipe_mukh = fields.Boolean(string="Delivery Pipe Mukh", tracking=True, default=True)
    generator = fields.Boolean(string="Generator", tracking=True, default=True)
    cetrifuse_machine = fields.Boolean(string="Cetrifuse Machine", tracking=True, default=True)
    other_equipment = fields.Boolean(string="Other Equipment", tracking=True, default=True)
    lab_assiatant = fields.Char(string="Lab Assistant", tracking=True)
    in_charge = fields.Char(string="In Charge", tracking=True)
    remark = fields.Text(string="Remark", tracking=True)
    state = fields.Selection([('draft', 'Draft'), ('submit', 'Submitted')], string="State", default='draft',
                             tracking=True)

    current_stock = fields.Float(
        string="Current Stock",
        compute="_compute_current_stock",
        default=0.0,
    )

    @api.depends('warehouse_id')
    def _compute_current_stock(self):
        for rec in self:
            product = self.env['product.product'].sudo().sudo().search([('is_milk', '=', True)], limit=1)
            locations = self.env['stock.location'].sudo().search(
                [('usage', '=', 'internal'), ('warehouse_id', '=', rec.warehouse_id.id)])
            quants = self.env['stock.quant'].sudo().search(
                [('product_id', '=', product.id), ('location_id', 'in', locations.ids)])
            if quants:
                rec.current_stock = sum(quants.mapped('quantity')) - sum(quants.mapped('reserved_quantity'))
            else:
                rec.current_stock = 0.0

    def button_submit(self):
        for rec in self:
            if rec.state == 'draft':
                rec.state = 'submit'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                if vals.get('chilling_center_id'):
                    company = self.env['res.company'].sudo().browse(vals['chilling_center_id'])
                else:
                    company = self.env.company

                prefix = ''.join(word[0] for word in company.name.split() if word).upper()

                seq = self.env['ir.sequence'].next_by_code('milk.cleaning') or '00000'

                vals['name'] = f"{prefix}-{seq}"

        return super(MilkCleaning, self).create(vals_list)

    @api.depends('cip_start_time', 'cip_end_time')
    def _compute_total_time(self):
        for rec in self:
            if rec.cip_start_time and rec.cip_end_time:
                delta = rec.cip_end_time - rec.cip_start_time
                rec.total_time = delta.total_seconds() / 3600
            else:
                rec.total_time = 0.0

    def unlink(self):
        for rec in self:
            if rec.state == 'submit':
                raise UserError(_('You can not delete any submitted record!'))

        return super(MilkCleaning, self).unlink()

    def action_export_excel(self):
        import io, base64, xlsxwriter

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Milk Cleaning Report')

        group_header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1, 'fg_color': '#D9E1F2'
        })
        sub_header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1, 'text_wrap': True
        })
        cell_format = workbook.add_format({
            'align': 'center', 'valign': 'vcenter', 'border': 1
        })
        bool_yes = workbook.add_format({'align': 'center', 'border': 1, 'bg_color': '#C6EFCE'})
        bool_no = workbook.add_format({'align': 'center', 'border': 1, 'bg_color': '#FFC7CE'})

        sheet.merge_range("A1:AI1", "BRAC Dairy & Food Project", group_header_format)
        sheet.merge_range("A2:AI2", "Milk Cleaning Record Sheet", group_header_format)

        rec = self[0] if self else None
        sheet.merge_range("A3:J3",
                          f"Chilling Center : {rec.chilling_center_id.name if rec and rec.chilling_center_id else ''}",
                          group_header_format)
        sheet.merge_range("K3:T3", f"Month : {rec.date.strftime('%B') if rec and rec.date else ''}",
                          group_header_format)
        sheet.merge_range("U3:AI3", f"Year : {rec.date.year if rec and rec.date else ''}", group_header_format)

        sheet.merge_range("A5:H5", "Milk Cooling Tank CIP", group_header_format)
        sheet.merge_range("I5:P5", "Personal Hygiene", group_header_format)
        sheet.merge_range("Q5:X5", "Lab Equipment Hygiene", group_header_format)
        sheet.merge_range("Y5:AC5", "Milk Handling related Instruments", group_header_format)
        sheet.merge_range("AD5:AF5", "Other Equipment", group_header_format)
        sheet.merge_range("AG5:AI5", "Evaluator", group_header_format)

        # === Sub-Headers ===
        headers = [
            # CIP
            "Date", "CIP Start Time", "75°C Hot Water (10 min)", "3% SU-120 (10 min)", "70-80°C Hot Water (10-20 min)",
            "Normal Water (10-20 min)", "CIP End Time", "Total Time (Hrs)",
            # Personal Hygiene
            "Worker Health", "Dress", "Nail", "Hair", "Apron", "Hair Cap", "Mask", "Gumboot",
            # Lab Equipment Hygiene
            "Lacto Meter", "Cylinder", "Pipette", "Test Tube", "Test Tube Rack",
            "Butyro Meter", "Butyro Meter Rack", "Lab Table",
            # Milk Handling
            "Milk Can", "Strainer Cloth", "Milk Receiving Tank", "Delivery Pipe", "Delivery Pipe Mouth",
            # Other Equipment
            "Generator", "Centrifuge Machine", "Other Equipment",
            # Evaluator
            "Lab Assistant", "In-Charge", "Remarks"
        ]
        for col, text in enumerate(headers):
            sheet.write(5, col, text, sub_header_format)

        row = 6
        for rec in self:
            values = [
                rec.date.strftime("%Y-%m-%d") if rec.date else "",
                rec.cip_start_time.strftime("%Y-%m-%d %H:%M") if rec.cip_start_time else "",
                "Yes" if rec.seventy_five_hot_water else "No",
                "Yes" if rec.three_su_one_twenty else "No",
                "Yes" if rec.seventy_eighty_hot_water else "No",
                "Yes" if rec.normal_water else "No",
                rec.cip_end_time.strftime("%Y-%m-%d %H:%M") if rec.cip_end_time else "",
                rec.total_time or "",

                "Yes" if rec.worker_health else "No",
                "Yes" if rec.dress else "No",
                "Yes" if rec.nail else "No",
                "Yes" if rec.hair else "No",
                "Yes" if rec.appron else "No",
                "Yes" if rec.hair_cap else "No",
                "Yes" if rec.mask else "No",
                "Yes" if rec.gamboot else "No",

                "Yes" if rec.lacto_meter else "No",
                "Yes" if rec.cylinder else "No",
                "Yes" if rec.pipette else "No",
                "Yes" if rec.test_tube else "No",
                "Yes" if rec.test_tube_rack else "No",
                "Yes" if rec.beutaro_meter else "No",
                "Yes" if rec.beutaro_meter_rack else "No",
                "Yes" if rec.lab_table else "No",

                "Yes" if rec.milk_can else "No",
                "Yes" if rec.chakni_kapor else "No",
                "Yes" if rec.milk_receive_tank else "No",
                "Yes" if rec.delivery_pipe else "No",
                "Yes" if rec.delivery_pipe_mukh else "No",

                "Yes" if rec.generator else "No",
                "Yes" if rec.cetrifuse_machine else "No",
                "Yes" if rec.other_equipment else "No",

                rec.lab_assiatant or "",
                rec.in_charge or "",
                rec.remark or "",
            ]
            for col, val in enumerate(values):
                if val == "Yes":
                    sheet.write(row, col, val, bool_yes)
                elif val == "No":
                    sheet.write(row, col, val, bool_no)
                else:
                    sheet.write(row, col, val, cell_format)
            row += 1

        sheet.set_column(0, len(headers), 20)

        workbook.close()
        output.seek(0)
        file_data = output.read()
        output.close()

        attachment = self.env['ir.attachment'].create({
            'name': 'milk_cleaning_report.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(file_data),
            'res_model': 'milk.cleaning',
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }
