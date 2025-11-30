import io
import base64
import xlsxwriter
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class MilkCollection(models.Model):
    _name = 'milk.collection'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Milk Collection'
    _order = 'date desc'

    def _get_default_warehouse(self):
        return self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id),
                                                   ('is_main_collection_point', '=', True)],
                                                  limit=1)

    name = fields.Char(string='Milk Collection Reference', required=True, default='New', readonly=True, copy=False)
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today, tracking=True)
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center", required=True, tracking=True,
                                         domain=[('is_chilling_center', '=', True)],
                                         default=lambda self: self.env.company.id)
    area_id = fields.Many2one('area.area', string="Area", related='chilling_center_id.area_id', store=True)
    region_id = fields.Many2one('region.region', string="Region", related='area_id.region_id', store=True)
    shift = fields.Selection([('am', 'AM'), ('pm', 'PM')], string="Shift", tracking=True, required=True)
    milk_collection_line_ids = fields.One2many('milk.collection.line', 'milk_collection_id', string="Collections")
    state = fields.Selection([('draft', 'Draft'), ('confirm', 'Confirm'), ('consumption', 'Consumption Done'),
                              ('complete', 'Complete'), ('cancel', 'Cancel')], string="State", default='draft',
                             tracking=True)

    total_milk_quantity = fields.Float(string="Total Milk Quantity (Ltr)", compute="_compute_total_amount", store=True)
    total_milk_quantity_kg = fields.Float(string="Total Milk Quantity (KG)", compute="_compute_total_amount", store=True)
    avg_fat = fields.Float(string="Average Fat", compute="_compute_total_amount", store=True)
    avg_clr = fields.Float(string="Average CLR", compute="_compute_total_amount", store=True)
    avg_snf = fields.Float(string="Average SNF", compute="_compute_total_amount", store=True)
    avg_price = fields.Float(string="Average Price (Ltr)", compute="_compute_total_amount", store=True)
    total_price = fields.Float(string="Total Price (Ltr)", compute="_compute_total_amount", store=True)
    avg_rate = fields.Float(string="Average Rate (Ltr)")
    total_number_of_can = fields.Float(string="Total Number of Can", compute="_compute_total_amount", store=True)
    chemical_consumption_line_ids = fields.One2many('milk.chemical.consumption.line', 'collection_id',
                                                    string="Chemical Consumption Lines")
    volume_consumption_line_ids = fields.One2many('milk.volume.chemical.consumption.line', 'collection_id',
                                                  string="Volume Consumption Lines")
    stock_picking_ids = fields.One2many('stock.picking', 'milk_collection_id', string="Transfers")
    warehouse_id = fields.Many2one('stock.warehouse', string="Collection Stock (Point)", tracking=True,
                                   domain="[('company_id', '=', chilling_center_id)]", default=_get_default_warehouse)
    picking_count = fields.Integer(string="Picking Count", compute="_compute_picking_count", store=True)
    account_move_ids = fields.One2many('account.move', 'milk_collection_id', string="Collection Journal Entries")
    account_move_count = fields.Integer(string="Journal Count", compute="_compute_account_move_count", store=True)
    bonus_move_count = fields.Integer(string="Bonus Journal Count", compute="_compute_bonus_move_count", store=True)
    incentive_move_count = fields.Integer(string="Incentive Journal Count", compute="_compute_incentive_move_count",
                                          store=True)
    notes = fields.Html(string="Notes")
    active = fields.Boolean(default=True)

    @api.depends('account_move_ids')
    def _compute_account_move_count(self):
        for rec in self:
            rec.account_move_count = len(rec.account_move_ids.filtered(lambda move: move.is_collection_bill == True)) \
                if rec.account_move_ids else 0

    @api.depends('account_move_ids')
    def _compute_bonus_move_count(self):
        for rec in self:
            rec.bonus_move_count = len(rec.account_move_ids.filtered(lambda move: move.is_collection_bonus == True)) \
                if rec.account_move_ids else 0

    @api.depends('account_move_ids')
    def _compute_incentive_move_count(self):
        for rec in self:
            rec.incentive_move_count = len(rec.account_move_ids.filtered(lambda move: move.is_collection_incentive == True)) \
                if rec.account_move_ids else 0

    def action_view_account_move(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Journal Entries',
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'domain': [('milk_collection_id', '=', self.id), ('is_collection_bill', '=', True)],
            'context': {'create': False, 'delete': False, 'edit': False},
        }

    def action_view_account_move_bonus(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Journal Entries',
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'domain': [('milk_collection_id', '=', self.id), ('is_collection_bonus', '=', True)],
            'context': {'create': False, 'delete': False, 'edit': False},
        }

    def action_view_account_move_incentive(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Journal Entries',
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'domain': [('milk_collection_id', '=', self.id), ('is_collection_incentive', '=', True)],
            'context': {'create': False, 'delete': False, 'edit': False},
        }

    @api.depends('stock_picking_ids')
    def _compute_picking_count(self):
        for rec in self:
            rec.picking_count = len(rec.stock_picking_ids) if rec.stock_picking_ids else 0

    def action_views_picking(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Transfers',
            'view_mode': 'list,form',
            'res_model': 'stock.picking',
            'domain': [('milk_collection_id', '=', self.id)],
            'context': {'create': False, 'delete': False, 'edit': False},
        }

    @api.depends('milk_collection_line_ids.quantity',
                 'milk_collection_line_ids.quantity_kg',
                 'milk_collection_line_ids.fat_kg',
                 'milk_collection_line_ids.clr_kg',
                 'milk_collection_line_ids.snf_kg',
                 'milk_collection_line_ids.amount',
                 'milk_collection_line_ids.total_can')
    def _compute_total_amount(self):
        for rec in self:
            lines = rec.milk_collection_line_ids
            total_qty = sum(lines.mapped('quantity')) or 0
            total_qty_kg = sum(lines.mapped('quantity_kg')) or 0
            total_amt = sum(lines.mapped('amount')) or 0
            total_can = sum(lines.mapped('total_can')) or 0

            total_fat_kg = sum(lines.mapped('fat_kg')) or 0
            total_clr_kg = sum(lines.mapped('clr_kg')) or 0
            total_snf_kg = sum(lines.mapped('snf_kg')) or 0

            rec.total_milk_quantity = total_qty
            rec.total_price = total_amt
            rec.total_number_of_can = total_can
            rec.total_milk_quantity_kg = total_qty_kg

            rec.avg_fat = (total_fat_kg / total_qty_kg) * 100 if total_qty_kg else 0
            rec.avg_clr = total_clr_kg / total_qty_kg if total_qty_kg else 0
            rec.avg_snf = (total_snf_kg / total_qty_kg) * 100 if total_qty_kg else 0

            rec.avg_price = total_amt / total_qty if total_qty else 0


    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            chilling_center_id = vals.get('chilling_center_id') or self.env.company.id
            warehouse_id = vals.get('warehouse_id')
            collection_date = vals.get('date') or fields.Date.context_today(self)

            cleaning_exists = self.env['milk.cleaning'].sudo().search_count([
                ('date', '=', collection_date),
                ('chilling_center_id', '=', chilling_center_id),
                ('warehouse_id', '=', warehouse_id),
                ('state', '=', 'submit')
            ])

            if not cleaning_exists:
                raise UserError(_("Please enter the milk cleaning record for the selected date!"))

            if vals.get('name', 'New') == 'New':
                company = self.env['res.company'].sudo().browse(chilling_center_id)
                prefix = ''.join(word[0].upper() for word in company.name.split() if word)
                seq = self.env['ir.sequence'].next_by_code('milk.collection') or '0000'
                vals['name'] = f"{prefix}-{seq}"

        return super(MilkCollection, self).create(vals_list)

    def unlink(self):
        for rec in self:
            if rec.state == 'complete':
                raise UserError(_('You can not delete any completed record!'))

        return super(MilkCollection, self).unlink()

    # def button_confirm(self):
    #     self.ensure_one()
    #     StockPicking = self.env['stock.picking'].sudo()
    #
    #     if self.state != 'draft':
    #         raise UserError(_("Only draft records can be confirmed."))
    #
    #     milk_moves = []
    #     for line in self.milk_collection_line_ids:
    #         if line.quantity > 0:
    #             milk_moves.append((0, 0, {
    #                 'name': f"Milk Collection - {line.partner_id.name}",
    #                 'milk_collection_line_id': line.id,
    #                 'product_id': line.product_id.id,
    #                 'product_uom_qty': line.quantity,
    #                 'quantity': line.quantity,
    #                 'product_uom': line.uom_id.id,
    #                 # 'location_id': self.chilling_center_id.stock_location_source_id.id,
    #                 # 'location_dest_id': self.chilling_center_id.stock_location_dest_id.id,
    #             }))
    #
    #     if milk_moves:
    #         collection_picking = StockPicking.create({
    #             'picking_type_id': self.env.ref('stock.picking_type_in').id,
    #             'origin': self.name,
    #             'move_ids_without_package': milk_moves,
    #             'milk_collection_id': self.id
    #         })
    #
    #         collection_picking.button_validate()
    #
    #     chemical_moves = []
    #     for line in self.chemical_consumption_line_ids:
    #         if line.quantity > 0:
    #             chemical_moves.append((0, 0, {
    #                 'name': f"Chemical Consumption - {line.product_id.name}",
    #                 'product_id': line.product_id.id,
    #                 'product_uom_qty': line.quantity,
    #                 'quantity': line.quantity,
    #                 'product_uom': line.uom_id.id,
    #                 # 'location_id': self.chilling_center_id.stock_location_dest_id.id,
    #                 # 'location_dest_id': self.env.ref('stock.stock_location_stock').id,
    #             }))
    #
    #     if chemical_moves:
    #         consumption_picking = StockPicking.create({
    #             'picking_type_id': self.env.ref('stock.picking_type_out').id,
    #             'origin': self.name,
    #             'move_ids_without_package': chemical_moves,
    #             'milk_collection_id': self.id
    #         })
    #
    #         consumption_picking.button_validate()
    #
    #     self.state = 'confirm'

    def button_confirm(self):
        for rec in self:
            if rec.state == 'draft':
                rec.state = 'confirm'

    def button_create_consumption(self):
        self.ensure_one()

        if self.state != 'confirm':
            raise UserError(_("Only confirm records can be validated!"))

        chilling_center = self.chilling_center_id
        chemical_consumption = chilling_center.active_chemical_consumption_id
        if not chemical_consumption:
            raise UserError(_("Please set Chemical Consumption in Configuration!"))

        self._generate_chemical_consumption_lines(chemical_consumption)
        self._generate_volume_consumption_lines(chemical_consumption)

        self.state = 'consumption'

    def _generate_chemical_consumption_lines(self, chemical_consumption):
        chem_lines = []
        for line in chemical_consumption.consumption_line_ids:
            chem_lines.append((0, 0, {
                'consumption_line_id': line.id,
                'name': line.name,
                'product_id': line.product_id.id,
            }))
        self.chemical_consumption_line_ids = chem_lines

    def _generate_volume_consumption_lines(self, chemical_consumption):
        vol_lines = []
        for coll_line in self.milk_collection_line_ids:
            for vline in chemical_consumption.volume_consumption_ids:
                if coll_line.quantity >= vline.minimum_volume:
                    vol_lines.append((0, 0, {
                        'consumption_line_id': vline.id,
                        'name': f"{vline.name} Test - {coll_line.partner_id.name}",
                        'product_id': vline.product_id.id,
                        'quantity': vline.quantity,
                    }))
        self.volume_consumption_line_ids = vol_lines

    def button_validate(self):
        self.ensure_one()

        if self.state != 'consumption':
            raise UserError(_("Only consumption records can be validated!"))

        chilling_center = self.chilling_center_id
        if not chilling_center.milk_source_location_id or not chilling_center.chemical_consumption_location_id:
            raise UserError(
                _("Please configure Milk Source Location and Chemical Consumption Location in company settings!"))

        self._create_milk_picking()
        self._create_chemical_consumption_picking()
        self._create_volume_consumption_picking()
        self._create_account_move()
        self._create_bonus_account_move()
        self._create_incentive_account_move()

        self.state = 'complete'

    def _create_milk_picking(self):
        chilling_center = self.chilling_center_id
        milk_source_loc = chilling_center.milk_source_location_id
        milk_destination_warehouse = self.env['stock.warehouse'].sudo().search([('company_id', '=', chilling_center.id),
                                                                                ('is_main_collection_point', '=', True)],
                                                                               limit=1)
        if not milk_destination_warehouse:
            raise UserError(_("Main Collection Point not found!"))

        picking = self.env['stock.picking'].sudo().create({
            'picking_type_id': milk_destination_warehouse.in_type_id.id,
            'location_id': milk_source_loc.id,
            'location_dest_id': milk_destination_warehouse.lot_stock_id.id,
            'origin': self.name,
            'milk_collection_id': self.id
        })

        total_qty = sum(line.quantity for line in self.milk_collection_line_ids)
        lines = self.milk_collection_line_ids

        move = self.env['stock.move'].sudo().create({
            'name': _("Milk Collected"),
            'product_id': lines[0].product_id.id,
            'product_uom_qty':total_qty,
            'quantity': total_qty,
            'product_uom': lines[0].product_id.uom_id.id,
            'location_id': milk_source_loc.id,
            'location_dest_id': milk_destination_warehouse.lot_stock_id.id,
            'picking_id': picking.id,
        })

        picking.move_ids_without_package = [(6, 0, [move.id])]
        picking.sudo().button_validate()

        return picking

    def _create_chemical_consumption_picking(self):
        if not self.chemical_consumption_line_ids:
            return

        chilling_center = self.chilling_center_id
        main_cp = self.env['stock.warehouse'].sudo().search([('company_id', '=', chilling_center.id),
                                                             ('is_main_collection_point', '=', True)], limit=1)
        if not main_cp:
            raise UserError(_("Main Collection Point not found!"))

        chem_source_loc = main_cp.lot_stock_id
        chem_dest_loc = chilling_center.chemical_consumption_location_id

        picking = self.env['stock.picking'].sudo().create({
            'picking_type_id': main_cp.int_type_id.id,
            'location_id': chem_source_loc.id,
            'location_dest_id': chem_dest_loc.id,
            'origin': f"Chemical Consumption - {self.name}",
            'milk_collection_id': self.id
        })

        moves = []
        for line in self.chemical_consumption_line_ids:
            move = self.env['stock.move'].sudo().create({
                'name': line.name,
                'product_id': line.product_id.id,
                'product_uom_qty': line.quantity,
                'quantity': line.quantity,
                'product_uom': line.product_id.uom_id.id,
                'location_id': chem_source_loc.id,
                'location_dest_id': chem_dest_loc.id,
                'picking_id': picking.id,
            })
            moves.append(move.id)

        picking.move_ids_without_package = [(6, 0, moves)]

        picking.button_validate()

    def _create_volume_consumption_picking(self):
        if not self.volume_consumption_line_ids:
            return

        chilling_center = self.chilling_center_id
        main_cp = self.env['stock.warehouse'].sudo().search([('company_id', '=', chilling_center.id),
                                                             ('is_main_collection_point', '=', True)], limit=1)
        if not main_cp:
            raise UserError(_("Main Collection Point not found!"))

        chem_source_loc = main_cp.lot_stock_id
        chem_dest_loc = chilling_center.chemical_consumption_location_id

        picking = self.env['stock.picking'].sudo().create({
            'picking_type_id': main_cp.int_type_id.id,
            'location_id': chem_source_loc.id,
            'location_dest_id': chem_dest_loc.id,
            'origin': f"Volume Consumption - {self.name}",
            'milk_collection_id': self.id
        })

        moves = []
        for line in self.volume_consumption_line_ids:
            move = self.env['stock.move'].sudo().create({
                'name': line.name,
                'product_id': line.product_id.id,
                'product_uom_qty': line.quantity,
                'quantity': line.quantity,
                'product_uom': line.product_id.uom_id.id,
                'location_id': chem_source_loc.id,
                'location_dest_id': chem_dest_loc.id,
                'picking_id': picking.id,
            })
            moves.append(move.id)

        picking.move_ids_without_package = [(6, 0, moves)]

        picking.button_validate()

    def button_cancel(self):
        for rec in self:
            if rec.state == 'complete':
                raise UserError(_("You can't cancel a completed record!"))

            rec.state = 'cancel'

    def _create_account_move(self):
        journal = self.chilling_center_id.milk_collection_journal_id

        if not journal:
            raise UserError(_("Please set a Bill Journal for the Chilling Center!"))

        for line in self.milk_collection_line_ids:
            move = self.env['account.move'].sudo().create({
                'ref': self.name,
                'date': self.date,
                'journal_id': journal.id,
                'company_id': self.chilling_center_id.id,
                'milk_collection_id': self.id,
                'milk_collection_line_id': line.id,
                'is_collection_bill': True,
                'line_ids': [
                    (0, 0, {
                        'partner_id': line.partner_id.id,
                        'account_id': line.partner_id.property_account_payable_id.id,
                        'name': f"{line.partner_id.name} - Collection - {self.name}",
                        'debit': 0.0,
                        'credit': line.amount,
                        'company_id': self.chilling_center_id.id,
                        'milk_collection_line_id': line.id,
                        'milk_collection_id': self.id
                    }),
                    (0, 0, {
                        'partner_id': line.partner_id.id,
                        'account_id': line.product_id.property_account_expense_id.id or line.product_id.categ_id.property_account_expense_categ_id.id,
                        'name': f"{line.partner_id.name} - Collection - {self.name}",
                        'debit': line.amount,
                        'credit': 0.0,
                        'company_id': self.chilling_center_id.id,
                        'milk_collection_line_id': line.id,
                        'milk_collection_id': self.id
                    }),
                ],
            })

            line.bill_move_id = move.id
            move.action_post()

    def _create_bonus_account_move(self):
        journal = self.chilling_center_id.collection_bonus_journal_id
        account = self.chilling_center_id.collection_bonus_payable_account_id
        bonus_amount_per_ltr = self.chilling_center_id.bonus_amount

        if not journal or not account:
            raise UserError(_("Please set a Bonus Journal and Payable Account for the Chilling Center!"))

        if not self.milk_collection_line_ids:
            raise UserError(_("No collection lines found!"))

        product = self.milk_collection_line_ids[0].product_id
        expense_account = (
                product.property_account_expense_id.id
                or product.categ_id.property_account_expense_categ_id.id
        )

        line_vals = []
        total_bonus = 0.0

        for line in self.milk_collection_line_ids:
            bonus_amount = line.quantity * bonus_amount_per_ltr
            total_bonus += bonus_amount

            line_vals.append((0, 0, {
                'account_id': account.id,
                'partner_id': line.partner_id.id,
                'name': f"Milk Collection Deposit Refundable for {line.partner_id.name} - {self.name}",
                'debit': 0.0,
                'credit': bonus_amount,
                'company_id': self.chilling_center_id.id,
                'milk_collection_id': self.id,
            }))

        line_vals.append((0, 0, {
            'account_id': expense_account,
            'name': f"Milk Collection Bonus Expense - {self.name}",
            'debit': total_bonus,
            'credit': 0.0,
            'company_id': self.chilling_center_id.id,
            'milk_collection_id': self.id,
        }))

        move = self.env['account.move'].sudo().create({
            'ref': f"{self.name} - Bonus Journal Entry",
            'date': self.date,
            'journal_id': journal.id,
            'company_id': self.chilling_center_id.id,
            'milk_collection_id': self.id,
            'is_collection_bonus': True,
            'line_ids': line_vals,
        })

        self.milk_collection_line_ids.sudo().write({'bonus_move_id': move.id})

        move.action_post()

    def _create_incentive_account_move(self):
        company = self.chilling_center_id or self.env.company
        if not company.addition_account_id or not company.addition_deduction_journal_id:
            raise UserError(_("Please configure Addition Journal and Account for %s!") % company.name)

        move_lines = []

        total_addition = 0.0
        for line in self.milk_collection_line_ids:
            total_incentives = (
                    (line.carrying_amount or 0.0)
                    + (line.commission_amount or 0.0)
                    + (line.milk_purchase_incentive_amount or 0.0)
            )

            if not total_incentives:
                continue

            total_addition += total_incentives

            move_lines.append((0, 0, {
                'account_id': line.partner_id.property_account_payable_id.id,
                'partner_id': line.partner_id.id,
                'credit': total_incentives,
                'debit': 0.0,
                'company_id': company.id,
                'name': f"Carrying, Commission additions for {line.partner_id.name} ({self.name})",
                'milk_collection_line_id': line.id,
                'milk_collection_id': self.id,
            }))

        if not total_addition:
            return

        move_lines.append((0, 0, {
            'account_id': company.addition_account_id.id,
            'debit': total_addition,
            'credit': 0.0,
            'company_id': company.id,
            'name': f"Total Carrying, Commission additions for Milk Collection {self.name}",
            'milk_collection_id': self.id,
        }))

        move = self.env['account.move'].sudo().create({
            'date': self.date or fields.Date.context_today(self),
            'journal_id': company.addition_deduction_journal_id.id,
            'ref': f"Milk Collection Carrying, Commission Additions - {self.name}",
            'company_id': company.id,
            'milk_collection_id': self.id,
            'is_collection_incentive': True,
            'line_ids': move_lines,
        })

        move.sudo().action_post()
        self.milk_collection_line_ids.sudo().write({'incentive_move_id': move.id})

    def action_export_excel(self):
        # Get head office company
        head_office = self.env['res.company'].sudo().search([
            ('is_head_office', '=', True)
        ], limit=1)

        if not head_office:
            raise UserError("No Head Office company found!")

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Milk Collection Register')

        # Formats
        company_name_format = workbook.add_format({
            'bold': True,
            'font_size': 18,
            'align': 'center',
            'valign': 'vcenter',
            'fg_color': '#D9E1F2',
            'border': 1
        })

        company_address_format = workbook.add_format({
            'font_size': 10,
            'align': 'center',
            'valign': 'vcenter',
            'fg_color': '#E7E6E6',
            'border': 1
        })

        title_format = workbook.add_format({
            'bold': True,
            'font_size': 16,
            'align': 'center',
            'valign': 'vcenter',
            'fg_color': '#D9E1F2',
            'border': 1
        })

        group_header = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1,
            'fg_color': '#E7E6E6',
            'font_size': 11
        })

        header_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1,
            'text_wrap': True,
            'bg_color': '#4F81BD',
            'font_color': 'white'
        })

        cell_format = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'border': 1})

        # Column Headers
        headers = [
            "Serial No.", "Producer Code", "Legacy ID", "Producer / Society Member Name", "Milk Quantity",
            "Fat (%)", "CLR", "SNF", "Rate Per Litre", "Total Amount",
            "Organoleptic", "Soda", "Formalin", "Salt", "Sugar", "H2O2",
            "BRM Reading", "Starch", "Urea", "Acidity", "Alcohol", "COB", "pH", "Comments"
        ]
        total_columns = len(headers)

        row_index = 0

        # Write Company Name (Row 0)
        sheet.merge_range(row_index, 0, row_index, total_columns - 1,
                          head_office.name or '', company_name_format)
        sheet.set_row(row_index, 30)
        row_index += 1

        # Write Company Address (Row 1)
        company_address = head_office.street or ''
        sheet.merge_range(row_index, 0, row_index, total_columns - 1,
                          company_address, company_address_format)
        sheet.set_row(row_index, 20)
        row_index += 1

        # Write Title (Row 2)
        sheet.merge_range(row_index, 0, row_index, total_columns - 1,
                          "Milk Collection register", title_format)
        sheet.set_row(row_index, 25)
        row_index += 1

        # Record Information (Row 3)
        rec = self[0] if self else None
        sheet.merge_range(row_index, 0, row_index, 7,
                          f"Chilling Center : {rec.chilling_center_id.name if rec and rec.chilling_center_id else ''}",
                          group_header)
        sheet.merge_range(row_index, 8, row_index, 11,
                          f"Area : {rec.area_id.name or ''}", group_header)
        sheet.merge_range(row_index, 12, row_index, 16,
                          f"Region : {rec.region_id.name or ''}", group_header)
        sheet.merge_range(row_index, 17, row_index, 20,
                          f"Day : {rec.date.strftime('%A') if rec.date else ''}", group_header)
        sheet.merge_range(row_index, 21, row_index, 23,
                          f"Date : {rec.date.strftime('%d-%m-%Y') if rec and rec.date else ''}", group_header)
        sheet.set_row(row_index, 20)
        row_index += 1

        # Shift Information (Row 4)
        sheet.merge_range(row_index, 0, row_index, 7,
                          f"Shift : {rec.shift.title() if rec and rec.shift else ''}", group_header)
        sheet.set_row(row_index, 20)
        row_index += 1

        # Column Headers (Row 5)
        header_row = row_index
        for col, text in enumerate(headers):
            sheet.write(header_row, col, text, header_format)
        sheet.set_row(header_row, 30)
        row_index += 1

        # Data rows - Filter only lines with state 'complete'
        row = row_index
        serial = 1
        for line in rec.milk_collection_line_ids.filtered(lambda l: l.state == 'complete'):
            values = [
                serial,
                line.producer_code or "",
                line.partner_id.chilling_center_producer_code or "",
                line.partner_id.name or "",
                line.quantity or 0,
                line.fat or 0,
                line.clr or 0,
                line.snf or 0,
                line.rate_per_ltr or 0,
                line.amount or 0,
                "Yes" if line.organoleptic else "No",
                "Yes" if line.soda else "No",
                "Yes" if line.formalin else "No",
                "Yes" if line.salt else "No",
                "Yes" if line.sugar else "No",
                "Yes" if line.h2o2 else "No",
                "Yes" if line.brm_reading else "No",
                "Yes" if line.starch else "No",
                "Yes" if line.urea else "No",
                "Yes" if line.acidity else "No",
                "Yes" if line.alcohol else "No",
                "Yes" if line.cob else "No",
                "Yes" if line.ph else "No",
                line.comments or "",
            ]
            for col, val in enumerate(values):
                sheet.write(row, col, val, cell_format)
            serial += 1
            row += 1

        # Adjust columns
        sheet.set_column(0, len(headers) - 1, 18)

        workbook.close()
        output.seek(0)
        file_data = output.read()
        output.close()

        attachment = self.env['ir.attachment'].create({
            'name': 'milk_collection_report.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(file_data),
            'res_model': 'milk.collection',
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }



class MilkCollectionLine(models.Model):
    _name = 'milk.collection.line'
    _description = 'Milk Collection Line'

    def _get_default_product(self):
        milk_product = self.env['product.product'].sudo().search([('is_milk', '=', True)], limit=1)
        if not milk_product:
            raise UserError(_("Please create a milk product first!"))

        return milk_product

    name = fields.Char(string="Name", copy=False, readonly=True)
    milk_collection_id = fields.Many2one('milk.collection', string="Milk Collection", ondelete='cascade')
    collection_date = fields.Date(string="Collection Date", related='milk_collection_id.date', store=True)
    state = fields.Selection(related='milk_collection_id.state', store=True, string="Status")
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center",
                                         related='milk_collection_id.chilling_center_id', store=True)
    warehouse_id = fields.Many2one('stock.warehouse', string="Collection Point")
    location_id = fields.Many2one('stock.location', string="Cooling Tanker",
                                  domain="[('usage', '=', 'internal'), ('warehouse_id', '=', warehouse_id)]")
    partner_id = fields.Many2one('res.partner', string="Producer", required=True)
    producer_code = fields.Char(string="System Code", related='partner_id.producer_code', store=True)
    total_can = fields.Float(string="Total Can", default=0.0)
    product_id = fields.Many2one('product.product', string="Product", required=True, default=_get_default_product)
    uom_id = fields.Many2one('uom.uom', string="UoM", related='product_id.uom_id', store=True)
    quantity = fields.Float(string="Milk Quantity", required=True)
    bonus_per_ltr = fields.Float(string="Bonus Per Ltr", default=0.0, compute='_compute_bonus_per_ltr', store=True)
    carrying_cost_per_ltr = fields.Float(string="Carrying Cost Per Ltr", default=0.0, compute='_compute_additions_per_ltr')
    commission_per_ltr = fields.Float(string="Commission Per Ltr", default=0.0, compute='_compute_additions_per_ltr')
    milk_purchase_incentive_per_ltr = fields.Float(string="Milk Purchase Incentive Per Ltr", default=0.0, compute='_compute_additions_per_ltr')
    bonus_amount = fields.Float(string="Bonus Amount", default=0.0, compute='_compute_bonus_amount', store=True)
    carrying_amount = fields.Float(string="Carrying Amount", default=0.0, compute='_compute_total_addition_amount', store=True)
    commission_amount = fields.Float(string="Commission Amount", default=0.0, compute='_compute_total_addition_amount', store=True)
    milk_purchase_incentive_amount = fields.Float(string="Milk Purchase Incentive Amount", default=0.0, compute='_compute_total_addition_amount', store=True)
    fat = fields.Float(string="Fat", required=True)
    clr = fields.Float(string="CLR", required=True)
    snf = fields.Float(string="SNF", compute='_compute_snf', store=True)
    rate_per_ltr = fields.Float(string="Rate Per Ltr", compute='_compute_rate_per_ltr', store=True, default=0.0)
    amount = fields.Float(string="Total Amount", compute='_compute_amount', store=True)
    comments = fields.Text(string="Comments")
    bill_move_id = fields.Many2one('account.move', string="Bill")
    bonus_move_id = fields.Many2one('account.move', string="Bonus")
    incentive_move_id = fields.Many2one('account.move', string="Incentive")
    organoleptic = fields.Boolean(string="Organoleptic", default=True)
    soda = fields.Boolean(string="Soda", default=True,)
    formalin = fields.Boolean(string="Formalin", default=True)
    salt = fields.Boolean(string="Salt", default=True)
    sugar = fields.Boolean(string="Sugar", default=True)
    h2o2 = fields.Boolean(string="H2O2", default=True)
    brm_reading = fields.Boolean(string="BRM Reading", default=True)
    starch = fields.Boolean(string="Starch", default=True)
    urea = fields.Boolean(string="Urea", default=True)
    acidity = fields.Boolean(string="Acidity", default=True)
    alcohol = fields.Boolean(string="Alcohol", default=True)
    cob = fields.Boolean(string="Cob", default=True)
    ph = fields.Boolean(string="PH", default=True)
    quantity_kg = fields.Float(string="Quantity (kg)", compute='_compute_quantity_kg', store=True, default=0.0)
    fat_kg = fields.Float(string="Fat (kg)", compute='_compute_fat_clr_snf_kg', store=True, default=0.0)
    clr_kg = fields.Float(string="CLR (kg)", compute='_compute_fat_clr_snf_kg', store=True, default=0.0)
    snf_kg = fields.Float(string="SNF (kg)", compute='_compute_fat_clr_snf_kg', store=True, default=0.0)

    @api.depends('quantity', 'clr')
    def _compute_quantity_kg(self):
        for line in self:
            if line.quantity and line.clr:
                line.quantity_kg = line.quantity * ((line.clr / 1000) + 1)
            else:
                line.quantity_kg = 0

    @api.depends('fat', 'clr', 'snf', 'quantity_kg')
    def _compute_fat_clr_snf_kg(self):
        for line in self:
            if line.quantity_kg and line.fat and line.clr and line.snf:
                line.fat_kg = (line.fat * line.quantity_kg) / 100
                line.clr_kg = (line.clr * line.quantity_kg)
                line.snf_kg = (line.snf * line.quantity_kg) / 100
            else:
                line.fat_kg = 0
                line.clr_kg = 0
                line.snf_kg = 0

    @api.depends('milk_collection_id.chilling_center_id.bonus_amount')
    def _compute_bonus_per_ltr(self):
        for line in self:
            line.bonus_per_ltr = line.milk_collection_id.chilling_center_id.bonus_amount or 0.0

    def _compute_additions_per_ltr(self):
        for line in self:
            line.carrying_cost_per_ltr = float(
                self.env['ir.config_parameter'].sudo().get_param('milk_collection.carrying_cost') or 0.0)
            line.commission_per_ltr = float(
                self.env['ir.config_parameter'].sudo().get_param('milk_collection.commission') or 0.0)
            line.milk_purchase_incentive_per_ltr = float(
                self.env['ir.config_parameter'].sudo().get_param('milk_collection.milk_purchase_incentive') or 0.0)

    @api.depends('quantity','carrying_cost_per_ltr','commission_per_ltr','milk_purchase_incentive_per_ltr')
    def _compute_total_addition_amount(self):
        for line in self:
            q = line.quantity or 0.0
            line.carrying_amount = q * (line.carrying_cost_per_ltr or 0.0)
            line.commission_amount = q * (line.commission_per_ltr or 0.0)
            line.milk_purchase_incentive_amount = q * (line.milk_purchase_incentive_per_ltr or 0.0)

    @api.depends('quantity', 'bonus_per_ltr')
    def _compute_bonus_amount(self):
        for line in self:
            if line.quantity and line.bonus_per_ltr:
                line.bonus_amount = line.quantity * line.bonus_per_ltr
            else:
                line.bonus_amount = 0.0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            partner = self.env['res.partner'].sudo().browse(vals.get('partner_id'))
            collection = self.env['milk.collection'].sudo().browse(vals.get('milk_collection_id'))
            if not collection.warehouse_id:
                raise UserError("Please select collection point for milk collection!")
            if partner and collection:
                vals['name'] = f"{partner.name} {collection.name or ''} {collection.shift or ''}"

        return super(MilkCollectionLine, self).create(vals_list)

    @api.onchange('milk_collection_id')
    def _onchange_milk_collection(self):
        if self.milk_collection_id and self.milk_collection_id.warehouse_id:
            self.warehouse_id = self.milk_collection_id.warehouse_id
            self.location_id = self.milk_collection_id.warehouse_id.lot_stock_id

    @api.depends('fat', 'clr', 'chilling_center_id.active_price_chart_id')
    def _compute_rate_per_ltr(self):
        for line in self:
            chart = line.chilling_center_id.active_price_chart_id
            if chart:
                match = chart.line_ids.filtered(lambda l: l.fat == line.fat and l.clr == line.clr)
                if match:
                    line.rate_per_ltr = match[0].price
                else:
                    # closest = min(chart.line_ids, key=lambda l: abs(l.fat - line.fat) + abs(
                    #     l.clr - line.clr)) if chart.line_ids else None
                    line.rate_per_ltr = 0
            else:
                raise UserError(_("Please set the price chart in the company settings first!"))

    @api.depends('fat', 'clr')
    def _compute_snf(self):
        for line in self:
            if line.fat and line.clr:
                line.snf = (line.fat / 5.0) + (line.clr / 4.0) + 0.14
            else:
                line.snf = 0.0

    @api.depends('quantity', 'rate_per_ltr')
    def _compute_amount(self):
        for line in self:
            line.amount = line.quantity * line.rate_per_ltr if line.quantity and line.rate_per_ltr else 0.0

    @api.constrains('fat', 'clr')
    def _check_fat_clr(self):
        for line in self:
            price_chart = line.chilling_center_id.active_price_chart_id
            if price_chart:
                minimum_fat = min(price_chart.line_ids, key=lambda l: l.fat).fat
                maximum_fat = max(price_chart.line_ids, key=lambda l: l.fat).fat
                minimum_clr = min(price_chart.line_ids, key=lambda l: l.clr).clr
                maximum_clr = max(price_chart.line_ids, key=lambda l: l.clr).clr
                if line.fat < minimum_fat or line.fat > maximum_fat or line.clr < minimum_clr or line.clr > maximum_clr:
                    raise UserError(
                        f"Fat and CLR values must be between {minimum_fat} and {maximum_fat} and between {minimum_clr} and {maximum_clr}!")

    @api.onchange('fat', 'clr')
    def _onchange_fat_clr(self):
        for line in self:
            if not line.fat or not line.clr:
                return

            chart = line.chilling_center_id.active_price_chart_id
            if not chart or not chart.line_ids:
                return

            minimum_fat = min(chart.line_ids.mapped('fat'))
            maximum_fat = max(chart.line_ids.mapped('fat'))
            minimum_clr = min(chart.line_ids.mapped('clr'))
            maximum_clr = max(chart.line_ids.mapped('clr'))

            if line.fat < minimum_fat or line.fat > maximum_fat or \
                    line.clr < minimum_clr or line.clr > maximum_clr:
                line.fat = line.clr = 0
                return {
                    'warning': {
                        'title': "Invalid Fat/CLR",
                        'message': (
                            f"Fat must be {minimum_fat}–{maximum_fat} and "
                            f"CLR must be {minimum_clr}–{maximum_clr}!"
                        )
                    }
                }

    @api.constrains('quantity')
    def _check_quantity(self):
        for line in self:
            if line.quantity <= 0:
                raise UserError("Quantity must be greater than zero!")

    @api.constrains('total_can')
    def _check_total_can(self):
        for line in self:
            if line.total_can <= 0:
                raise UserError("Total Can must be greater than zero!")


class MilkChemicalConsumptionLine(models.Model):
    _name = 'milk.chemical.consumption.line'
    _description = 'Milk Chemical Consumption Line'

    collection_id = fields.Many2one('milk.collection', string="Collection", ondelete='cascade')
    consumption_line_id = fields.Many2one('chemical.consumption.line', string="Consumption Line")
    name = fields.Char(string="Test Name")
    product_id = fields.Many2one('product.product', string="Product")
    uom_id = fields.Many2one('uom.uom', string="Unit of Measure", related='product_id.uom_id', store=True)
    quantity = fields.Float(string="Quantity", compute='_compute_quantity', store=True)

    @api.depends('collection_id.total_number_of_can', 'consumption_line_id.quantity')
    def _compute_quantity(self):
        for line in self:
            cans = line.collection_id.total_number_of_can or 0.0
            per_can = line.consumption_line_id.quantity or 0.0
            if cans and per_can:
                line.quantity = cans * per_can
            else:
                line.quantity = 0.0


class MilkVolumeChemicalConsumptionLine(models.Model):
    _name = 'milk.volume.chemical.consumption.line'
    _description = 'Milk Volume Chemical Consumption Line'

    collection_id = fields.Many2one('milk.collection', string="Collection", ondelete='cascade')
    consumption_line_id = fields.Many2one('volume.chemical.consumption', string="Consumption Line")
    name = fields.Char(string="Test Name")
    product_id = fields.Many2one('product.product', string="Product")
    uom_id = fields.Many2one('uom.uom', string="Unit of Measure", related='product_id.uom_id', store=True)
    quantity = fields.Float(string="Quantity")



class ResPartner(models.Model):
    _inherit = 'res.partner'

    milk_collection_line_ids = fields.One2many('milk.collection.line', 'partner_id', string="Milk Collection Lines")
    milk_collection_count = fields.Integer(string="Milk Collection Count", compute='_compute_milk_collection_count', store=True)
    producer_service_ids = fields.One2many('producer.service', 'partner_id', string="Producer Services")
    producer_service_count = fields.Integer(string="Producer Service Count", compute='_compute_producer_service_count', store=True)

    is_dropout_producer = fields.Boolean(string="Is Dropout Producer", default=False)

    @api.model
    def _cron_make_dropout_producer(self):
        active_producers = self.sudo().search(['|', ('is_farmer', '=', True),
                                                    ('is_society_manager', '=', True)])

        for producer in active_producers:
            last_collection = self.env['milk.collection.line'].sudo().search([
                ('partner_id', '=', producer.id),
                ('state', '=', 'complete')
            ], order='collection_date desc', limit=1)

            if not last_collection:
                producer.is_dropout_producer = False
                continue

            last_collection_date = last_collection.collection_date
            today = fields.Date.context_today(self)
            days_since_last_collection = (today - last_collection_date).days
            if days_since_last_collection > 360:
                producer.is_dropout_producer = True
                producer.message_post(
                    body=f"{producer.name} has been marked as dropout producer by the system!",
                )

    @api.depends('producer_service_ids')
    def _compute_producer_service_count(self):
        for partner in self:
            partner.producer_service_count = len(partner.producer_service_ids) if partner.producer_service_ids else 0

    def action_view_producer_service(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Producer Services',
            'res_model': 'producer.service',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.producer_service_ids.ids)],
            'context': {'create': False, 'delete': False},
        }

    @api.depends('milk_collection_line_ids')
    def _compute_milk_collection_count(self):
        for partner in self:
            partner.milk_collection_count = len(partner.milk_collection_line_ids) if partner.milk_collection_line_ids else 0

    def action_view_milk_collection(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Milk Collection Lines',
            'res_model': 'milk.collection.line',
            'view_mode': 'list',
            'views': [[self.env.ref('milk_collection.view_milk_collection_line_list').id, 'list']],
            'domain': [('partner_id', '=', self.id)],
            'context': {'create': False, 'delete': False, 'edit': False},
        }
