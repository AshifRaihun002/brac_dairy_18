import io
import base64
import xlsxwriter
from odoo import api, models, fields, _
from odoo.exceptions import UserError


class ResPartner(models.Model):
    _inherit = "res.partner"
    _rec_names_search = ['complete_name', 'email', 'ref', 'vat', 'company_registry', "producer_code", "mobile", "chilling_center_producer_code"]


    @api.depends('name', 'chilling_center_producer_code')
    def _compute_display_name(self):
        for record in self:
            name_parts = [record.name or '']
            if record.chilling_center_producer_code:
                name_parts.append(f"[{record.chilling_center_producer_code}]")
            record.display_name = ' '.join(name_parts)

    @api.depends('street', 'street2', 'city', 'state_id', 'zip', 'country_id', 'village', 'post_office', 'upazila_id', 'district_id', 'division_id')
    def _compute_contact_address(self):
        """Override contact_address to include custom address fields with titles"""
        for partner in self:
            address_parts = []

            # Standard Odoo address fields
            if partner.street:
                address_parts.append(partner.street)
            if partner.street2:
                address_parts.append(partner.street2)
            if partner.city:
                address_parts.append(partner.city)
            if partner.zip:
                address_parts.append(partner.zip)

            # Custom address fields with titles - some side by side to save space
            village_po_line = []
            if partner.village:
                village_po_line.append(f"Village: {partner.village}")
            if partner.post_office:
                village_po_line.append(f"PO: {partner.post_office}")
            if village_po_line:
                address_parts.append(", ".join(village_po_line))

            # Administrative divisions - side by side
            admin_line = []
            if partner.upazila_id:
                admin_line.append(f"Upazila: {partner.upazila_id.name}")
            if partner.district_id:
                admin_line.append(f"District: {partner.district_id.name}")
            if admin_line:
                address_parts.append(", ".join(admin_line))

            if partner.division_id:
                address_parts.append(f"Division: {partner.division_id.name}")

            # State and Country
            if partner.state_id:
                address_parts.append(partner.state_id.name)
            if partner.country_id:
                address_parts.append(partner.country_id.name)

            partner.contact_address = '\n'.join(address_parts) if address_parts else ''

    is_farmer = fields.Boolean(string="Is Farmer", default=False)
    is_society_manager = fields.Boolean(string="Is Society Manager", default=False)
    is_model_farmer = fields.Boolean(string="Is Model Farmer", default=False)
    active_status = fields.Selection([
        ('active', 'Active'),
        ('inactive', 'Inactive')
    ], string="Active Status", tracking=True)
    area_id = fields.Many2one('area.area', string="Area", tracking=True)
    region_id = fields.Many2one('region.region', related='area_id.region_id', store=True, string="Region", tracking=True)
    father_husband_name = fields.Char(string="Father / Husband Name", tracking=True)
    village = fields.Char(string="Village")
    post_office = fields.Char(string="Post Office")
    upazila_id = fields.Many2one('misl.upazila', string="Upazila", tracking=True)
    district_id = fields.Many2one('misl.district', string="District", tracking=True, related='upazila_id.district_id',
                                  store=True, readonly=False)
    division_id = fields.Many2one('misl.division', string="Division", tracking=True, related='district_id.division_id',
                                  store=True, readonly=False)

    # Override contact_address field to make it properly computed with our custom logic
    contact_address = fields.Text(string="Complete Address", compute="_compute_contact_address", store=True)

    nationality = fields.Selection([
        ('bangladeshi', 'Bangladeshi'),
        ('others', 'Others')], string="Nationality", tracking=True)
    gender = fields.Selection([
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other')], string="Gender", tracking=True)
    marital_status = fields.Selection([
        ('married', 'Married'),
        ('single', 'Single'),
        ('widowed', 'Widowed'),
    ], string="Marital Status (Producer)", tracking=True)
    nid_number = fields.Char(string="NID Number", tracking=True)
    mobile_number = fields.Char(string="Mobile Number", tracking=True)
    dairy_milk_prod = fields.Float(string="Daily Milk Production (Ltr)", tracking=True)
    present_milking_cow = fields.Char(string="Present Milking Cow", tracking=True)
    account_holder_name = fields.Char(string="Account Holder Name", tracking=True)
    account_number = fields.Char(string="Account Number", tracking=True)
    bank_id = fields.Many2one('res.bank', string="Producer Bank", tracking=True)
    branch_id = fields.Many2one('branch.configuration', string="Branch", tracking=True)
    routing_number = fields.Char(string="Routing Number", tracking=True, related='branch_id.routing_number', store=True)
    bank_attachment = fields.Binary(string="Bank Attachment")

    bkash_account_number = fields.Char(string="Bkash Account Number", tracking=True)
    bkash_account_holder_name = fields.Char(string="Bkash Account Holder Name", tracking=True)
    bkash_attachment = fields.Binary(string="Bkash Attachment")
    registration_id = fields.Many2one(comodel_name='producer.registration', string="Registration Reference", copy=False)
    producer_code = fields.Char(string="System Code", tracking=True)
    chilling_center_producer_code = fields.Char(string="Producer Code", tracking=True)
    cross = fields.Integer (string="Cross", tracking=True, default=0)
    local_cows = fields.Integer (string="Local Cows", tracking=True, default=0)
    heifer = fields.Integer (string="Heifer", tracking=True, default=0)
    calf = fields.Integer (string="Calf", tracking=True, default=0)
    bulls = fields.Integer (string="Bulls", tracking=True, default=0)
    total_cows = fields.Integer (string="Total Cattle", compute='_compute_total_cows', store=True)
    update_cattle_info = fields.Boolean(string="Update Cattle Info", default=False, compute='_compute_update_cattle_info')
    update_payment_info = fields.Boolean(string="Update Payment Info", default=False, compute='_compute_update_payment_info')
    registration_date = fields.Date(string="Registration Date", related='registration_id.registration_date', store=True)
    active_payment_method = fields.Selection([
        ('bkash', 'Bkash'),
        ('bank', 'Bank')
    ], string="Active Payment Method", tracking=True)
    nominee_attachment = fields.Binary(string="Nominee Attachment")
    nominee_name = fields.Char(string="Nominee Name", tracking=True)
    spouse_name = fields.Char(string="Spouse Name", tracking=True)
    collection_point_id =  fields.Many2one('stock.warehouse', string="Collection Point")
    producer_transfer_line_ids = fields.One2many('producer.transfer.history', 'producer_id', string="Producer Transfer History")

    blood_group = fields.Selection([
        ('A+', 'A+'),
        ('A-', 'A-'),
        ('B+', 'B+'),
        ('B-', 'B-'),
        ('O+', 'O+'),
        ('O-', 'O-'),
        ('AB+', 'AB+'),
        ('AB-', 'AB-'),
    ], string="Blood Group", tracking=True)

    religion = fields.Selection([
        ('islam', 'Islam'),
        ('hindu', 'Hinduism'),
        ('christian', 'Christian'),
        ('buddhism', 'Buddhism'),
        ('others', 'Others'),
    ], string="Religion", tracking=True, default='islam')
    approved_date = fields.Date(string="Approved Date", tracking=True)
    milk_sale_of_previous_company = fields.Char(string="Milk Sale of Previous Company", tracking=True)

    producer_history_change_line_ids = fields.One2many('producer.status.change.history', 'producer_id',
                                                       string="Producer Status Change History")

    @api.depends_context('uid')
    def _compute_update_payment_info(self):
        for record in self:
            record.update_payment_info = self.env.user.has_group(
                "producer_management.group_update_payment_info"
            )

    @api.depends_context('uid')
    def _compute_update_cattle_info(self):
        for record in self:
            record.update_cattle_info = self.env.user.has_group(
                "producer_management.group_update_cattle_info"
            )

    @api.depends('cross', 'local_cows', 'heifer', 'calf', 'bulls')
    def _compute_total_cows(self):
        for record in self:
            record.total_cows = record.cross + record.local_cows + record.heifer + record.calf + record.bulls

    @api.constrains('chilling_center_producer_code')
    def _check_chilling_center_producer_code(self):
        for record in self:
            if record.chilling_center_producer_code:
                existing_record = self.sudo().search([
                    ('chilling_center_producer_code', '=', record.chilling_center_producer_code),
                    ('id', '!=', record.id),
                    ('company_id', '=', record.company_id.id)
                ], limit=1)
                if existing_record:
                    raise UserError(_("This producer code is already registered with another producer!"))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("is_farmer") or vals.get("is_society_manager"):
                if not vals.get("producer_code"):
                    company = vals.get("company_id") and self.env["res.company"].sudo().browse(
                        vals["company_id"]) or self.env.company

                    prefix = ''.join(word[0] for word in company.name.split() if word).upper()

                    role_suffix = ""
                    if vals.get("is_farmer"):
                        role_suffix = "FM"
                    elif vals.get("is_society_manager"):
                        role_suffix = "SM"

                    seq = self.env["ir.sequence"].next_by_code("producer.code") or "000001"

                    vals["producer_code"] = f"{prefix}-{role_suffix}-{seq}"

        return super().create(vals_list)

    def action_cancel_model_farmer_status(self):
        """Cancel model farmer status and set is_model_farmer to False"""
        for partner in self:
            if not partner.is_model_farmer:
                raise UserError(_("This partner is not a model farmer."))

            # Check if there are any active model farmer applications
            active_applications = self.env['model.farmer'].search([
                ('farmer_id', '=', partner.id),
                ('state', 'in', ['draft', 'confirmed', 'submit_for_approval'])
            ])

            if active_applications:
                raise UserError(_("Cannot cancel model farmer status. There are active model farmer applications for this partner."))

            # Set is_model_farmer to False
            partner.write({'is_model_farmer': False})

            # Log the cancellation in chatter
            partner.message_post(
                body=_("Model farmer status has been cancelled by %s") % self.env.user.name,
                message_type='notification'
            )

            # Return notification with reload
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Success'),
                    'message': _('Model farmer status has been cancelled successfully. The page will refresh.'),
                    'type': 'success',
                    'next': {'type': 'ir.actions.client', 'tag': 'reload'}
                }
            }

    def action_export_producer_excel(self):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Producer Report')

        # === Formats ===
        group_header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1, 'fg_color': '#D9E1F2'
        })
        sub_header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1, 'text_wrap': True
        })
        cell_format = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'border': 1})

        # === Group header colors ===
        cattle_color = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1, 'fg_color': '#FFE699'
        })  # Yellow
        mobile_color = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1, 'fg_color': '#F4CCCC'
        })  # Pink
        bank_color = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1, 'fg_color': '#FFF2CC'
        })  # Cream
        status_color = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1, 'fg_color': '#D9EAD3'
        })  # Green

        # === Head office info ===
        head_office = self.env['res.company'].sudo().search([
            ('is_head_office', '=', True)
        ], limit=1)
        if not head_office:
            raise UserError("No Head Office company found!")

        sheet.merge_range("A1:AO1", head_office.name or "", group_header_format)
        sheet.merge_range("A2:AO2", ", ".join(filter(None, [
            head_office.street, head_office.street2, head_office.city,
            head_office.state_id.name if head_office.state_id else ""
        ])), group_header_format)
        sheet.merge_range("A3:AO3", "Producer Information Report", group_header_format)

        # === Column headers ===
        headers = [
            "Producer Code", "CC Name", "CC Code", "CP Name", "Legacy ID", "Name", "Society/Farmer",
            "Region", "Area", "District", "Division", "Upazila",
            "Village", "Post Office", "Mobile Number", "NID", "Nationality",
            "Father/Husband", "Gender", "Marital Status", "DOB", "Blood Group", "Religion", "Nominee",

            # Cattle Info
            "Cross", "Local Cows", "Heifer", "Calf", "Total Cows",

            # Mobile Banking
            "Bkash No", "Bkash Holder", "Bkash Attachment",

            # Bank Info
            "Account No", "Account Holder", "Bank", "Branch", "Routing No",

            # Status Info
            "Registration Date", "Status", "Reopen Date", "Remarks"
        ]

        # === Group headers (Row 4) ===
        sheet.merge_range("A4:X4", "", group_header_format)
        sheet.merge_range("Y4:AC4", "CATTLE INFORMATION", cattle_color)
        sheet.merge_range("AD4:AF4", "MOBILE BANKING", mobile_color)
        sheet.merge_range("AG4:AK4", "BANK INFORMATION", bank_color)
        sheet.merge_range("AL4:AO4", "STATUS INFORMATION", status_color)

        # === Sub headers (Row 5) ===
        for col, text in enumerate(headers):
            sheet.write(4, col, text, sub_header_format)

        # === Data (starts from row 6) ===
        row = 5
        for partner in self:
            status_change = self.env['producer.status.change'].sudo().search(
                [('producer_id', '=', partner.id)],
                order='create_date desc',
                limit=1
            )

            values = [
                partner.producer_code or "",
                partner.company_id.name or "",
                partner.company_id.cc_code or "",
                # status_change.company_id.name if status_change else "",
                # status_change.company_code if status_change else "",
                partner.collection_point_id.name or "",
                partner.chilling_center_producer_code or "",
                partner.name or "",
                "Farmer" if partner.is_farmer else "Society Manager" if partner.is_society_manager else "",
                partner.region_id.name or "",
                partner.area_id.name or "",
                partner.district_id.name or "",
                partner.division_id.name or "",
                partner.upazila_id.name or "",
                # partner.company_id.name or "",

                partner.village or "",
                partner.post_office or "",
                partner.mobile_number or partner.mobile or "",
                partner.nid_number or "",
                dict(partner._fields['nationality'].selection).get(partner.nationality, ""),
                partner.father_husband_name or "",
                dict(partner._fields['gender'].selection).get(partner.gender, ""),
                dict(partner._fields['marital_status'].selection).get(partner.marital_status, ""),
                partner.birthdate_date.strftime("%Y-%m-%d") if getattr(partner, 'birthdate_date', False) else "",
                getattr(partner, 'blood_group', "") or "",
                getattr(partner, 'religion', "") or "",
                getattr(partner, 'nominee_name', "") or "",

                partner.cross or 0,
                partner.local_cows or 0,
                partner.heifer or 0,
                partner.calf or 0,
                partner.total_cows or 0,

                partner.bkash_account_number or "",
                partner.bkash_account_holder_name or "",
                "Yes" if partner.bkash_attachment else "No",

                partner.account_number or "",
                partner.account_holder_name or "",
                partner.bank_id.name or "",
                partner.branch_id.name or "",
                partner.routing_number or "",

                partner.registration_date.strftime("%Y-%m-%d") if partner.registration_date else "",
                dict(partner._fields['active_status'].selection).get(partner.active_status, "") or "",
                status_change.effective_date.strftime(
                    "%Y-%m-%d") if status_change and status_change.effective_date else "",
                partner.registration_id.remarks or "",
            ]

            for col, val in enumerate(values):
                sheet.write(row, col, val, cell_format)
            row += 1

        # === Formatting ===
        sheet.set_column(0, len(headers), 18)
        sheet.freeze_panes(5, 0)  # Freeze headers

        # === Save and Download ===
        workbook.close()
        output.seek(0)
        file_data = output.read()
        output.close()

        attachment = self.env['ir.attachment'].create({
            'name': 'producer_information_report.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(file_data),
            'res_model': 'res.partner',
            'res_id': self[0].id if self else False,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }


class StockWarehouse(models.Model):
    _inherit = 'stock.warehouse'

    producer_ids = fields.One2many('res.partner', 'collection_point_id', string="Producers")
    producer_count = fields.Integer(compute='_compute_producer_count', store=True)

    @api.depends('producer_ids')
    def _compute_producer_count(self):
        for warehouse in self:
            warehouse.producer_count = len(warehouse.producer_ids) if warehouse.producer_ids else 0

    def action_view_producers(self):
        self.ensure_one()
        return {
            'name': 'Producers',
            'type': 'ir.actions.act_window',
            'res_model': 'res.partner',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.producer_ids.ids)],
            'context': {'create': False, 'delete': False},
            'target': 'current',
        }


class ProducerTransferHistory(models.Model):
    _name = 'producer.transfer.history'
    _description = 'Producer Transfer History'

    producer_id = fields.Many2one('res.partner', string='Producer')
    transfer_date = fields.Date(string='Transfer Date')
    source_company_id = fields.Many2one('res.company', string='Previous Chilling Center')
    destination_company_id = fields.Many2one('res.company', string='New Chilling Center')
    transfer_id = fields.Many2one('producer.transfer', string='Transfer Reference')
    source_collection_point_id = fields.Many2one('stock.warehouse', string='Previous Collection Point')
    destination_collection_point_id = fields.Many2one('stock.warehouse', string='New Collection Point')
    previous_legacy_id = fields.Char(string='Previous Legacy ID')
    new_legacy_id = fields.Char(string='New Legacy ID')


class ProducerStatusChangeHistory(models.Model):
    _name = 'producer.status.change.history'
    _description = 'Producer Status Change History'

    producer_id = fields.Many2one('res.partner', string='Producer')
    type = fields.Selection([('activate', 'Activate'), ('deactivate', 'Deactivate')], string='Type')
    date = fields.Date(string='Date')
    remarks = fields.Text(string='Remarks')
    status_change_id = fields.Many2one('producer.status.change', string='Reference')
