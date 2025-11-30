import logging
from odoo import models, fields, api, _, Command
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)


class InheritFleetTrip(models.Model):
    _inherit = 'fleet.trip'
    unloading_id = fields.Many2one('milk.unloading', string="Unloading")


class InheritWeightManagement(models.Model):
    _inherit = 'weight.management'

    unloading_adjustment_ids = fields.One2many('unloading.adjusted.values', 'weight_id',
                                               string='Adjustment Weight Line')


class AccountMove(models.Model):
    _inherit = 'account.move'

    unloading_id = fields.Many2one('milk.unloading', string="Unloading")
    invoice_id = fields.Many2one('account.move', string="CC Invoice")
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center")

class MilkUnloading(models.Model):
    """
    Manages the entire milk unloading process for a single trip.
    This record is created when a QC-approved tanker is ready for unloading.
    """
    _name = 'milk.unloading'
    _description = 'Milk Unloading Process'
    _order = 'create_date desc'
    _inherit = ["mail.thread", "mail.activity.mixin"]

    @api.model
    def _valid_field_parameter(self, field, name):
        # Allow 'tracking' parameter for state field
        if name == 'tracking' and field.name == 'state':
            return True
        return super()._valid_field_parameter(field, name)

    name = fields.Char(default='New', copy=False, string='Unloading No.')
    # The domain ensures users can only select tankers ready for unloading.
    trip_id = fields.Many2one('fleet.trip', string="Trip", required=True,
                              domain="[('state', '=', 'awaiting_unloading')]")
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle No', related='trip_id.vehicle_id', store=True,
                                 readonly=True)
    weight_management_id = fields.Many2one('weight.management', string='Weight Management',
                                           related='trip_id.weight_management_id', store=True, readonly=True)
    unloading_adjustment_ids = fields.One2many('unloading.adjusted.values', 'unloading_id',
                                               string='Adjustment Weight Line')
    gross_weight = fields.Float(string="Gross Weight (Kgs)", related='weight_management_id.gross_weight', store=True)
    dispatch_weight = fields.Float(string="Dispatch Weight (Kgs)", related='weight_management_id.dispatch_weight'
                                   )
    challan_ids = fields.One2many('milk.transfer', 'weight_management_id', string="Challans",
                                  compute='_compute_challan_ids')

    is_partial_unload = fields.Boolean(string="Partial Unload", default=True, compute='_compute_partial_unload')
    is_fully_unload = fields.Boolean(string="Fully Unload", default=False, compute='_compute_partial_unload')

    is_vendor_bill_created = fields.Boolean(string="Is Vendor Bill Created", default=False)
    vendor_bills = fields.One2many('account.move', 'unloading_id', string="Vendor Bills")
    is_fc_filled = fields.Boolean(string="Is FC filled", related='weight_management_id.is_fc_filled')
    is_mc_filled = fields.Boolean(string="Is MC filled", related='weight_management_id.is_mc_filled')
    is_rc_filled = fields.Boolean(string="Is RC filled", related='weight_management_id.is_rc_filled')

    fc_weight = fields.Float(string="FC Weight", related='weight_management_id.fc_weight')
    mc_weight = fields.Float(string="MC Weight", related='weight_management_id.mc_weight')
    rc_weight = fields.Float(string="RC Weight", related='weight_management_id.rc_weight')

    @api.depends('trip_id')
    def _compute_challan_ids(self):
        for rec in self:
            # rec.challan_ids = [6, 0, rec.trip_id.milk_transfer_ids.ids]
            if rec.challan_ids:
                rec.challan_ids = [[6, 0, []]]
            rec.challan_ids = rec.trip_id.milk_transfer_ids.ids

    unloading_date_time = fields.Datetime(string="Unloading Time", default=fields.Datetime.now)
    outlet_seal_no = fields.Char(string="Outlet Seal No.", related='vehicle_id.outlet_lock_number')
    unload_operator = fields.Many2one('hr.employee', string="Unload Operator")
    remarks = fields.Text(string="Remarks")

    is_fc_unloaded = fields.Boolean(string="FC Unloaded", default=False, compute='_compute_is_chamber_unloaded',
                                    store=True)
    is_mc_unloaded = fields.Boolean(string="MC Unloaded", default=False, compute='_compute_is_chamber_unloaded',
                                    store=True)
    is_rc_unloaded = fields.Boolean(string="RC Unloaded", default=False, compute='_compute_is_chamber_unloaded',
                                    store=True)
    unloading_qc_ids = fields.One2many('unloading.qc.line', 'unloading_id', string="Unloading QC")

    # @api.depends('unloading_line_ids.compartment_fc', 'unloading_line_ids.compartment_mc',
    #              'unloading_line_ids.compartment_rc')
    # def _compute_is_chamber_unloaded(self):
    #     for rec in self:
    #         rec.is_fc_unloaded = rec.unloading_line_ids.compartment_fc
    #         rec.is_mc_unloaded = rec.unloading_line_ids.compartment_mc
    #         rec.is_rc_unloaded = rec.unloading_line_ids.compartment_rc

    @api.depends('is_fc_filled', 'is_mc_filled', 'is_rc_filled', 'is_fc_unloaded', 'is_mc_unloaded', 'is_fc_unloaded')
    def _compute_partial_unload(self):
        for rec in self:
            rec.is_fully_unload = all(((rec.is_fc_filled == rec.is_fc_unloaded),
                                       (rec.is_mc_filled == rec.is_mc_unloaded),
                                       (rec.is_rc_filled == rec.is_rc_unloaded)))
            rec.is_partial_unload = not rec.is_fully_unload

    state = fields.Selection([
        ('draft', 'Draft'),
        ('in_progress', 'In Progress'),
        ('done', 'Done'),
        ('validate', 'Validated'),
        ('cancel', 'Cancelled'),
    ], string='Status', default='draft', tracking=True)

    unloading_line_ids = fields.One2many('milk.unloading.line', 'unloading_id', string="Compartment Details")
    total_unloaded_qty = fields.Float(string="Total Unloaded Qty (Kgs)", compute='_compute_total_unloaded_qty',
                                      store=True)
    ###qc informations
    factory_qc_id = fields.Many2one('milk.qc.check', string="Factory QC", related='trip_id.factory_qc_id', store=True)

    fc_mbrt = fields.Integer(string="FC MBRT", related='factory_qc_id.fc_mbrt')
    mc_mbrt = fields.Integer(string="MC MBRT", related='factory_qc_id.fc_mbrt')
    rc_mbrt = fields.Integer(string="RC MBRT", related='factory_qc_id.fc_mbrt')

    fc_sp_gr = fields.Float(string="FC SP GR", related='factory_qc_id.fc_sp_gr')
    mc_sp_gr = fields.Float(string="MC SP GR", related='factory_qc_id.fc_sp_gr')
    rc_sp_gr = fields.Float(string="RC SP GR", related='factory_qc_id.fc_sp_gr')

    fc_fat = fields.Float(string="FC FAT", related='factory_qc_id.fc_fat')
    mc_fat = fields.Float(string="MC FAT", related='factory_qc_id.fc_fat')
    rc_fat = fields.Float(string="RC FAT", related='factory_qc_id.fc_fat')

    fc_clr = fields.Float(string="FC CLR", related='factory_qc_id.fc_clr')
    mc_clr = fields.Float(string="MC CLR", related='factory_qc_id.fc_clr')
    rc_clr = fields.Float(string="RC CLR", related='factory_qc_id.fc_clr')

    fc_snf = fields.Float(string="FC SNF", related='factory_qc_id.fc_snf')
    mc_snf = fields.Float(string="MC SNF", related='factory_qc_id.fc_snf')
    rc_snf = fields.Float(string="RC SNF", related='factory_qc_id.fc_snf')

    fc_acidity = fields.Float(string="FC Acidity", related='factory_qc_id.fc_acidity')
    mc_acidity = fields.Float(string="MC Acidity", related='factory_qc_id.fc_acidity')
    rc_acidity = fields.Float(string="RC Acidity", related='factory_qc_id.fc_acidity')

    fc_alcohol = fields.Selection(string="FC Alcohol", related='factory_qc_id.fc_alcohol')
    mc_alcohol = fields.Selection(string="MC Alcohol", related='factory_qc_id.fc_alcohol')
    rc_alcohol = fields.Selection(string="RC Alcohol", related='factory_qc_id.fc_alcohol')

    fc_temp = fields.Float(string="FC Temp", related='factory_qc_id.fc_temp')
    mc_temp = fields.Float(string="MC Temp", related='factory_qc_id.fc_temp')
    rc_temp = fields.Float(string="RC Temp", related='factory_qc_id.fc_temp')

    fc_quantity = fields.Float(string="FC Quantity", related='factory_qc_id.fc_quantity')
    mc_quantity = fields.Float(string="MC Quantity", related='factory_qc_id.fc_quantity')
    rc_quantity = fields.Float(string="RC Quantity", related='factory_qc_id.fc_quantity')

    fc_sugar_test = fields.Selection(string="FC Sugar Test", related='factory_qc_id.fc_sugar_test')
    mc_sugar_test = fields.Selection(string="MC Sugar Test", related='factory_qc_id.fc_sugar_test')
    rc_sugar_test = fields.Selection(string="RC Sugar Test", related='factory_qc_id.fc_sugar_test')

    fc_salt_test = fields.Selection(string="FC Salt Test", related='factory_qc_id.fc_salt_test')
    mc_salt_test = fields.Selection(string="MC Salt Test", related='factory_qc_id.fc_salt_test')
    rc_salt_test = fields.Selection(string="RC Salt Test", related='factory_qc_id.fc_salt_test')

    fc_result = fields.Selection(string="FC Result", related='factory_qc_id.fc_result')
    mc_result = fields.Selection(string="MC Result", related='factory_qc_id.fc_result')
    rc_result = fields.Selection(string="RC Result", related='factory_qc_id.fc_result')

    def calculate_base_price(self, fat_percent, clr):
        self.ensure_one()
        price_chart = self.env['factory.milk.price.chart'].search([], limit=1)

        if not price_chart or not price_chart.factory_line_ids:
            raise UserError("Price chart not found")

        match = price_chart.factory_line_ids.filtered(
            lambda l: l.fat_amount == fat_percent and l.clr_amount == clr
        )
        if match:
            base_price = match[0].price_amount
        else:
            closest = min(
                price_chart.factory_line_ids,
                key=lambda l: abs(l.fat_amount - fat_percent) + abs(l.clr_amount - clr)
            ) if price_chart.factory_line_ids else None
            base_price = closest.price_amount if closest else 0.0
        return base_price

    def create_vendor_bill(self):
        milk = self.env['product.product'].sudo().search([('is_factory_milk', '=', True)], limit=1)
        if not milk:
            raise UserError(_("Milk product not found"))
        for rec in self:
            if not rec.is_vendor_bill_created:
                for ch in rec.challan_ids:
                    ch.action_create_invoice()
                    for inv in ch.invoice_ids:
                        inv.action_post()
                    base_price = rec.calculate_base_price(ch.fat_factory_percent, ch.clr_factory)
                    if not ch.invoice_ids[0].id:
                        raise UserError("Invoice not found for Challan ID: %s" % ch.name)
                    vendor_bill = self.env['account.move'].create({
                        'move_type': 'in_invoice',
                        'invoice_id': ch.invoice_ids[0].id,
                        'partner_id': ch.chilling_center_id.partner_id.id,
                        'chilling_center_id': ch.chilling_center_id.id,
                        'company_id': self.env.company.id,
                        'date': ch.transfer_date or fields.Date.today(),
                        'invoice_date': ch.transfer_date or fields.Date.today(),
                        'invoice_line_ids': [(0, 0, {
                            'product_id': milk.id,
                            'quantity': ch.factory_qty_ltr,
                            'price_unit': base_price,
                        })]
                    })
                    vendor_bill.action_post()
                    rec.vendor_bills = [(4, vendor_bill.id)]
                rec.is_vendor_bill_created = True

    @api.model_create_multi
    def create(self, val_lists):
        for vals in val_lists:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('unloading.custom.sequence') or 'New'
        return super(MilkUnloading, self).create(val_lists)

    @api.depends('unloading_line_ids.unloaded_qty_kgs')
    def _compute_total_unloaded_qty(self):
        for rec in self:
            rec.total_unloaded_qty = sum(line.unloaded_qty_kgs for line in rec.unloading_line_ids)

    def action_unload_cancel(self):
        """
        Cancel the milk unloading process.
        - Sets the state to 'cancel'
        - Returns the related trip to 'awaiting_unload' state if it was in progress
        - Can be called from any state except 'done'
        """
        for rec in self:
            if rec.state == 'done':
                raise UserError(_("Cannot cancel an unloading that is already completed."))

            # Update the unloading record state
            rec.state = 'cancel'

            # If the trip is in progress, return it to awaiting_unload state
            if rec.trip_id.state == 'in_progress':
                rec.trip_id.write({
                    'state': 'awaiting_unload',
                    'unloading_id': False
                })

            _logger.info(f"Milk unloading {rec.name} has been cancelled.")
        return True

    def action_create_unload(self):
        self.ensure_one()
        if not self.trip_id.unloading_id:
            self.trip_id.unloading_id = self.id
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'milk.unloading.line',
            'name': 'Initiate Unload',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_unloading_id': self.id, 'default_weight_management_id': self.weight_management_id.id,
                        'default_initial_tare_weight': self.weight_management_id.total_tare_weight if self.weight_management_id.total_tare_weight else self.weight_management_id.gross_weight},
        }

    def action_view_unloading_qc(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'unloading.qc.line',
            'name': 'Unloading QC',
            'view_mode': 'list,form',
            'domain': [('unloading_id', '=', self.id)]
        }

    def action_confirm_unload(self):
        """
        This action finalizes the unloading process.
        - Updates DC quantities (Step 4.4.6)
        - Updates Silo inventory (Step 4.4.7)
        - Records the final tare weight
        - Moves the tanker to the next stage (Step 4.4.7)
        """
        self.ensure_one()
        if not self.unloading_line_ids:
            raise UserError(_("You must add at least one compartment line to unload."))

        # Step 4.4.6: Update DC Quantity
        # if self.weight_management_id.challan_ids:
        #     # Here, we simply write the total unloaded quantity to the challans.
        #     # This logic could be enhanced to distribute the quantity if needed.
        #     self.weight_management_id.challan_ids.write({'factory_qty_kg': self.total_unloaded_qty})

        for adj in self.unloading_adjustment_ids:
            adj.action_confirm_adjustment()
            adj.action_create_stock_move()
            # adj.write({'unloading_id': self.id})
        # Step 4.4.7: Update Inventory for each silo
        # for line in self.unloading_line_ids:
        #     if line.silo_id and line.unloaded_qty_kgs > 0:
        #         line.silo_id.current_stock_kgs += line.unloaded_qty_kgs

        # Record the final tare weight of the empty truck in the main weight management record
        # last_weight = 0
        # if self.unloading_line_ids:
        #     # The 'final_tare_weight' of the last unloaded compartment is the
        #     # final empty weight of the entire tanker.
        #     last_line = self.unloading_line_ids.sorted('id')[-1]
        #     last_weight = last_line.final_tare_weight
        #
        # if last_weight > 0 and self.weight_management_id:
        #     self.env['tare.weight.management'].create({
        #         'weight_management_id': self.weight_management_id.id,
        #         'weight_kgs': last_weight,
        #     })
        #     # This will trigger the re-computation of `total_tare_weight` on weight.management

        # Step 4.4.7: Update the trip's status to move it to the next stage
        self.trip_id.state = 'awaiting_cip'

        # Update vehicle state to 'awaiting_cip'
        if self.vehicle_id and self.vehicle_id.fleet_body_type == 'tanker':
            self.vehicle_id.write({
                'state': 'awaiting_cip'
            })

            # Post message on vehicle
            self.vehicle_id.message_post(
                body="Unloading completed. Vehicle is now awaiting CIP (Cleaning-in-Progress).",
                subject="Awaiting CIP"
            )

        self.write({'state': 'validate'})

        return True


class AdjustedUnloadingValues(models.Model):
    _name = 'unloading.adjusted.values'
    _order = 'create_date desc'
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(string='Name', default='New', tracking=True)
    tare_weight_id = fields.Many2one('tare.weight.management', string='Tare Weight')
    weight_id = fields.Many2one('weight.management', string='Weight', related='tare_weight_id.weight_management_id')
    unloading_id = fields.Many2one('milk.unloading', string='Milk Unloading', related='tare_weight_id.unloading_id')
    silo_id = fields.Many2one('silo.management', string="Destination Silo")
    plant_id = fields.Many2one('factory.plant', string="Plant", related='silo_id.plant_id')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Done'),
    ], string='State', default='draft')
    date = fields.Datetime(string="Date Time", default=fields.Datetime.now)
    compartment_fc = fields.Boolean(string="FC", default=False)
    compartment_mc = fields.Boolean(string="MC", default=False)
    compartment_rc = fields.Boolean(string="RC", default=False)
    is_weight_added = fields.Boolean(string="Is Weight Added in Silo", default=False, readonly=True)
    is_move_created = fields.Boolean(string="Is Move Created", default=False, readonly=True)
    factory_fat_percent = fields.Float(string="Factory Fat %")
    factory_fat = fields.Float(string="Fact. Fat Qty")
    factory_clr_percent = fields.Float(string="Fact CLR %")
    factory_snf_percent = fields.Float(string="Fact SNF %")
    factory_snf = fields.Float(string="Fact. SNF Qty")
    factory_temp = fields.Float(string="Fact. Temp")
    factory_acidity = fields.Float(string="Fact. Acidity")

    cc_fat_percent = fields.Float(string="CC Fat %")
    cc_fat = fields.Float(string="CC Fat Qty")
    cc_clr_percent = fields.Float(string="CC CLR %")
    cc_clr = fields.Float(string="CC CLR Qty")
    cc_snf_percent = fields.Float(string="CC SNF %")
    cc_snf = fields.Float(string="CC SNF Qty")

    cc_temp = fields.Float(string="CC Temp")
    cc_acidity = fields.Float(string="CC Acidity")

    weight_ltr = fields.Float(string="CC Weight (Lts)")
    weight = fields.Float(string="CC Weight (Kgs)")
    adjusted_factory_weight = fields.Float(string="Adj Fact Weight (Kgs)")
    adjusted_factory_weight_lts = fields.Float(string="Adj Fact Weight (Lts)")
    weight_diff = fields.Float(string="Weight Difference", compute='_calculate_difference')

    def action_confirm_adjustment(self):
        for rec in self:
            rec.state = 'done'

    def action_create_stock_move(self):
        for rec in self:
            if rec.state == 'done' and not rec.is_move_created:
                move_lines_out = []
                milk = self.env['product.product'].sudo().search([('is_factory_milk', '=', True)], limit=1)

                if not milk:
                    raise UserError(_("Milk product not found"))
                picking_out = self.env['stock.picking'].sudo().create({
                    'picking_type_id': rec.silo_id.location_id.warehouse_id.in_type_id.id,
                    'location_id': self.env.company.milk_transit_location_id.id,
                    'location_dest_id': rec.silo_id.location_id.id,
                    'origin': f'{rec.name}_{rec.id}',
                    'company_id': rec.silo_id.location_id.company_id.id
                })

                move_line = self.env['stock.move.line'].sudo().create({
                    'picking_id': picking_out.id,
                    'product_id': milk.id,
                    'quantity': rec.adjusted_factory_weight,
                    'fat_kg': rec.factory_fat,
                    'snf_kg': rec.factory_snf,
                    'location_id': self.env.company.milk_transit_location_id.id,
                    'location_dest_id': rec.silo_id.location_id.id,
                    'company_id': rec.silo_id.location_id.company_id.id
                })
                # move_line.sudo().write({'qty_done': rec.adjusted_factory_weight})
                # move_line.sudo().action_done()
                picking_out.sudo().button_validate()
                rec.silo_id._calculate_current_qc()
                rec.is_move_created = True

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals.get('name') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('unloading.qc.line.sequence') or '/'
        return super().create(vals_list)

    @api.depends('adjusted_factory_weight', 'weight')
    def _calculate_difference(self):
        for rec in self:
            rec.weight_diff = rec.adjusted_factory_weight - rec.weight


class UnloadingQCLine(models.Model):
    _name = 'unloading.qc.line'
    _description = 'Unloading QC Report'
    _order = 'name'
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(string='Name', default='New', tracking=True)
    silo_id = fields.Many2one('silo.management', string="Destination Silo")
    unloading_id = fields.Many2one('milk.unloading', string="Unloading")
    factory_fat_percent = fields.Float(string="Factory Fat Percent")
    cc_fat_percent = fields.Float(string="CC Fat Percent")
    factory_fat = fields.Float(string="Factory Fat Quantity")
    cc_fat = fields.Float(string="CC Fat Quantity")
    factory_snf_percent = fields.Float(string="Factory SNF Percent")
    cc_snf_percent = fields.Float(string="CC SNF Percent")
    factory_clr_percent = fields.Float(string="Factory Clr Percent")
    cc_clr_percent = fields.Float(string="CC Clr Percent")
    factory_temp = fields.Float(string="Factory Temp")
    cc_temp = fields.Float(string="CC Temp")
    factory_acidity = fields.Float(string="Factory Acidity")
    cc_acidity = fields.Float(string="CC Acidity")
    weight_kg = fields.Float(string="Weight (Kg)")
    weight_ltr = fields.Float(string="Weight (Ltr)")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals.get('name') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('unloading.qc.line.sequence') or '/'
        return super().create(vals_list)


class InheritSiloManagement(models.Model):
    _inherit = 'silo.management'

    unloading_qc_line_ids = fields.One2many('unloading.qc.line', 'silo_id', string='Unloading QC Line')
    unloading_qc_adjusted_ids = fields.One2many('unloading.adjusted.values', 'silo_id',
                                                string='Unloading Adjusted QC Line')
    current_fat_percent = fields.Float(string="Fat Silo (%)", store=True)
    current_clr_percent = fields.Float(string="Clr Silo (%)", store=True)
    current_snf_percent = fields.Float(string="SNF Silo (%)", store=True)
    current_temp = fields.Float(string="Temp Silo (°C)", store=True)
    current_fat_kg = fields.Float(string="Fat Silo (Kg)", store=True)
    current_clr_kg = fields.Float(string="Specific Gravity", digits=(12, 5), store=True)
    current_snf_kg = fields.Float(string="SNF Silo (Kg)", store=True)

    # def _add_weight(self, weight=0):
    #     for rec in self:
    #         rec.current_quantity += weight
    # @api.depends('unloading_qc_adjusted_ids.factory_snf_percent', 'unloading_qc_adjusted_ids.factory_fat')
    # def _calculate_fat_clr_snf(self):
    #     for rec in self:
    #         if not rec.current_quantity:
    #             continue
    #         if not rec.current_fat_kg:
    #             rec.current_fat_kg = rec.current_quantity * rec.current_fat_percent / 100
    #         else:
    #
    #         rec.current_clr_kg = rec.current_quantity * rec.current_clr_percent / 100
    #         rec.current_snf_kg = rec.current_quantity * rec.current_snf_percent / 100
    # 
    # @api.depends('unloading_qc_adjusted_ids.factory_fat_percent', 'unloading_qc_adjusted_ids.factory_snf_percent',
    #              'unloading_qc_adjusted_ids.factory_clr_percent', 'unloading_qc_adjusted_ids.factory_temp',
    #              'unloading_qc_adjusted_ids.adjusted_factory_weight', 'unloading_qc_adjusted_ids.state')
    def _calculate_current_qc(self):
        for rec in self:
            if not rec.unloading_qc_adjusted_ids:
                continue
            latest_tare_unloading_ids = rec.unloading_qc_adjusted_ids.sorted(key=lambda x: x.create_date, reverse=True)[
                0].tare_weight_id.unloading_adjustment_ids.ids
            all_unloading_qc_adjusted_ids = rec.unloading_qc_adjusted_ids.ids
            common_ids = list(set(latest_tare_unloading_ids) & set(all_unloading_qc_adjusted_ids))
            latest_unloading_ids = rec.unloading_qc_adjusted_ids.search([('id', 'in', common_ids)]).sorted(
                key=lambda x: x.create_date, reverse=True)

            if latest_unloading_ids:
                for latest_unloading_id in latest_unloading_ids:
                    if latest_unloading_id.state != 'done' or latest_unloading_id.is_weight_added:
                        continue
                    if not rec.current_fat_percent:
                        rec.current_fat_percent = latest_unloading_id.factory_fat_percent
                    else:
                        rec.current_fat_percent = (max(rec.current_fat_percent,
                                                       0) * rec.current_quantity + latest_unloading_id.factory_fat_percent * latest_unloading_id.adjusted_factory_weight) / (
                                                          rec.current_quantity + latest_unloading_id.adjusted_factory_weight)
                    if not rec.current_clr_percent:
                        rec.current_clr_percent = latest_unloading_id.factory_clr_percent
                    else:
                        rec.current_clr_percent = (max(rec.current_clr_percent,
                                                       0) * rec.current_quantity + latest_unloading_id.factory_clr_percent * latest_unloading_id.adjusted_factory_weight) / (
                                                          rec.current_quantity + latest_unloading_id.adjusted_factory_weight)

                    rec.current_clr_kg = 1 + (rec.current_clr_percent / 1000)
                    if not rec.current_snf_percent:
                        rec.current_snf_percent = latest_unloading_id.factory_snf_percent
                    else:
                        rec.current_snf_percent = (max(rec.current_snf_percent,
                                                       0) * rec.current_quantity + latest_unloading_id.factory_snf_percent * latest_unloading_id.adjusted_factory_weight) / (
                                                          rec.current_quantity + latest_unloading_id.adjusted_factory_weight)
                    if not rec.current_temp:
                        rec.current_temp = latest_unloading_id.factory_temp
                    else:
                        rec.current_temp = (max(rec.current_temp,
                                                0) * rec.current_quantity + latest_unloading_id.factory_temp * latest_unloading_id.adjusted_factory_weight) / (
                                                   rec.current_quantity + latest_unloading_id.adjusted_factory_weight)
                    # if not rec.current_fat_kg:
                    #     rec.current_fat_kg = latest_unloading_id.factory_fat
                    # else:
                    #     rec.current_fat_kg += latest_unloading_id.factory_fat
                    rec.current_fat_kg += latest_unloading_id.factory_fat
                    # if not rec.current_snf_kg:
                    #     rec.current_snf_kg = latest_unloading_id.factory_snf_percent * latest_unloading_id.adjusted_factory_weight * .01
                    # else:
                    #     rec.current_snf_kg += latest_unloading_id.factory_snf_percent * latest_unloading_id.adjusted_factory_weight * .01
                    rec.current_snf_kg += latest_unloading_id.factory_snf_percent * latest_unloading_id.adjusted_factory_weight * .01
                    rec.current_quantity += latest_unloading_id.adjusted_factory_weight
                    latest_unloading_id.is_weight_added = True

            else:
                rec.current_fat_percent = 0
                rec.current_clr_percent = 0
                rec.current_snf_percent = 0
                rec.current_temp = 0
                rec.current_fat_kg = 0
                rec.current_clr_kg = 0
                rec.current_snf_kg = 0

    def action_view_unloading_qc(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'unloading.adjusted.values',
            'name': 'Unloading QC',
            'domain': [('silo_id', '=', self.id)],
            'view_mode': 'list,form',
            'target': 'current',
        }


class InheritMilkTransfer(models.Model):
    _inherit = 'milk.transfer'

    weight_management_id = fields.Many2one('weight.management', string='Weight Management')

    factory_fc_qty_kg = fields.Float(string="Factory FC Qty (Ltr)")
    factory_mc_qty_kg = fields.Float(string="Factory MC Qty (Ltr)")
    factory_rc_qty_kg = fields.Float(string="Factory RC Qty (Ltr)")
    factory_qty_ltr = fields.Float(string="Factory Qty (ltr)", compute='_compute_factory_qty', store=True)
    factory_qty_kg = fields.Float(string="Factory Qty (Kg)", compute='_compute_factory_qty', store=True)

    @api.depends('factory_fc_qty_kg', 'factory_mc_qty_kg', 'factory_rc_qty_kg')
    def _compute_factory_qty(self):
        for rec in self:
            rec.factory_qty_ltr = rec.factory_fc_qty_kg + rec.factory_mc_qty_kg + rec.factory_rc_qty_kg
            rec.factory_qty_kg = rec.factory_qty_ltr * (1 + (rec.clr_factory / 1000))

    # @api.depends('clr_factory', 'factory_qty_kg')
    # def _compute_factory_qty_ltr(self):
    #     for rec in self:
    #         rec.factory_qty_ltr = rec.factory_qty_kg / (1 + (rec.clr_factory / 1000))

    # @api.depends('factory_qty_kg', 'chilling_center_id.litre_to_kg_factor')
    # def _compute_factory_qty_ltr(self):
    #     for record in self:
    #         if record.factory_qty_ltr and record.chilling_center_id:
    #             factor = record.chilling_center_id.litre_to_kg_factor or 1.027
    #             record.factory_qty_kg = record.factory_qty_ltr / factor
    #         else:
    #             record.factory_qty_kg = 0.0


class InheritTareWeightManagement(models.Model):
    _inherit = 'tare.weight.management'
    trip_id = fields.Many2one('fleet.trip', string="Trip", related='weight_management_id.trip_id', store=True)
    unloading_adjustment_ids = fields.One2many('unloading.adjusted.values', 'tare_weight_id',
                                               string='Adjustment Weight Line')
    unloading_id = fields.Many2one('milk.unloading', string="Unloading", related='trip_id.unloading_id')
    is_partial_unloading = fields.Boolean(string="Partial Unloading", related='unloading_id.is_partial_unload')
    milk_unloading_line_ids = fields.One2many('milk.unloading.line', 'weight_log_id', string='Milk Unloading Line',
                                              compute='_compute_milk_unloading_line_ids',store=True)
    # silo_id = fields.Many2one('silo.management', string="Destination Silo", related='milk_unloading_line_id.silo_id')
    compartment_fc = fields.Boolean(string="FC", default=False, compute='_compute_compartment')
    compartment_mc = fields.Boolean(string="MC", default=False, compute='_compute_compartment')
    compartment_rc = fields.Boolean(string="RC", default=False, compute='_compute_compartment')

    @api.depends('milk_unloading_line_ids')
    def _compute_compartment(self):
        for rec in self:
            rec.compartment_fc = any(rec.milk_unloading_line_ids.mapped('compartment_fc'))
            rec.compartment_mc = any(rec.milk_unloading_line_ids.mapped('compartment_mc'))
            rec.compartment_rc = any(rec.milk_unloading_line_ids.mapped('compartment_rc'))

    @api.depends('unloading_id')
    def _compute_milk_unloading_line_ids(self):
        for rec in self:
            if rec.unloading_id:
                rec.milk_unloading_line_ids = rec.unloading_id.unloading_line_ids.filtered(lambda x: not x.is_weighted)
            else:
                rec.milk_unloading_line_ids = []

    def _get_factory_quality(self, compartments):
        self.ensure_one()
        comp_qc = []
        agg_clr = 0
        count = 0
        for com in compartments:
            if com == 'fc':
                comp_qc.append(
                    {'compartment': 'fc', 'fat': self.weight_management_id.qc_id.fc_fat,
                     'clr': self.weight_management_id.qc_id.fc_clr,
                     'snf': self.weight_management_id.qc_id.fc_snf, 'temp': self.weight_management_id.qc_id.fc_temp,
                     'acidity': self.weight_management_id.qc_id.fc_acidity})
                agg_clr += self.weight_management_id.qc_id.fc_clr
                count += 1
            elif com == 'mc':
                comp_qc.append(
                    {'compartment': 'mc', 'fat': self.weight_management_id.qc_id.mc_fat,
                     'clr': self.weight_management_id.qc_id.mc_clr,
                     'snf': self.weight_management_id.qc_id.mc_snf, 'temp': self.weight_management_id.qc_id.mc_temp,
                     'acidity': self.weight_management_id.qc_id.mc_acidity})
                agg_clr += self.weight_management_id.qc_id.mc_clr
                count += 1
            elif com == 'rc':
                comp_qc.append(
                    {'compartment': 'rc', 'fat': self.weight_management_id.qc_id.rc_fat,
                     'clr': self.weight_management_id.qc_id.rc_clr,
                     'snf': self.weight_management_id.qc_id.rc_snf, 'temp': self.weight_management_id.qc_id.rc_temp,
                     'acidity': self.weight_management_id.qc_id.rc_acidity})
                agg_clr += self.weight_management_id.qc_id.rc_clr
                count += 1
        return comp_qc, agg_clr / count

    def _update_vehicle_occupancy(self, compartments):
        self.ensure_one()
        for comp in compartments:
            if comp == 'fc':
                self.weight_management_id.trip_id.vehicle_id.fc_occupied = 0
            elif comp == 'mc':
                self.weight_management_id.trip_id.vehicle_id.mc_occupied = 0
            elif comp == 'rc':
                self.weight_management_id.trip_id.vehicle_id.rc_occupied = 0

    def _get_challans(self, compartments, is_silo=False):
        self.ensure_one()
        challans = []
        challan_qty = 0
        comp = []
        for cmpt in compartments:
            if cmpt == 'fc':
                fc_challans = self.weight_management_id.challan_ids.filtered(lambda x: x.chamber_fc_quantity_ltr > 0)
                fc_qty = 0
                for fc_ch in fc_challans:
                    challans.append({'challan': fc_ch, 'cc_qty': fc_ch.chamber_fc_quantity_ltr, 'compartment': 'fc'})
                    challan_qty += fc_ch.chamber_fc_quantity_ltr
                    fc_qty += fc_ch.chamber_fc_quantity_ltr
                comp.append({'compartment': 'fc', 'qty': fc_qty, 'challans': fc_challans})
            elif cmpt == 'mc':
                mc_challans = self.weight_management_id.challan_ids.filtered(lambda x: x.chamber_mc_quantity_ltr > 0)
                mc_qty = 0
                for mc_ch in mc_challans:
                    challans.append({'challan': mc_ch, 'cc_qty': mc_ch.chamber_mc_quantity_ltr, 'compartment': 'mc'})
                    challan_qty += mc_ch.chamber_mc_quantity_ltr
                    mc_qty += mc_ch.chamber_mc_quantity_ltr
                comp.append({'compartment': 'mc', 'qty': mc_qty, 'challans': mc_challans})
            elif cmpt == 'rc':
                rc_challans = self.weight_management_id.challan_ids.filtered(lambda x: x.chamber_rc_quantity_ltr > 0)
                rc_qty = 0
                for rc_ch in rc_challans:
                    challans.append({'challan': rc_ch, 'cc_qty': rc_ch.chamber_rc_quantity_ltr, 'compartment': 'rc'})
                    challan_qty += rc_ch.chamber_rc_quantity_ltr
                    rc_qty += rc_ch.chamber_rc_quantity_ltr
                comp.append({'compartment': 'rc', 'qty': rc_qty, 'challans': rc_challans})
        # if not is_silo:
        #     return challans, challan_qty
        return challans, challan_qty, comp

    def _process_challans(self, comp_wise_challan):
        self.ensure_one()
        try:
            for comp in comp_wise_challan:
                if comp['compartment'] == 'fc':
                    comp['challan'].factory_fc_qty_kg = comp['factory_qty']
                elif comp['compartment'] == 'mc':
                    comp['challan'].factory_mc_qty_kg = comp['factory_qty']
                elif comp['compartment'] == 'rc':
                    comp['challan'].factory_rc_qty_kg = comp['factory_qty']
                comp['challan']._compute_factory_qty()
            return True
        except Exception as e:
            _logger.error(e)
            raise UserError(_(f"Error in challan processing.Error:{e}"))

    def _calculate_silo_adjusted_weight(self):
        for rec in self:
            unloading_compartments = (('rc' if rec.compartment_rc else ''), ('mc' if rec.compartment_mc else ''), (
                'fc' if rec.compartment_fc else ''))
            compartment_challans, challans_weight, comps = rec._get_challans(
                unloading_compartments)
            if not challans_weight:
                raise UserError(_("Challan's weight cannot be found"))
            compartment_qc, fac_avg_clr = rec._get_factory_quality(unloading_compartments)
            capture_weight = rec.current_tare_weight - rec.weight_kgs
            ##capture_weight to liter
            capture_weight_ltr = capture_weight / (1 + (fac_avg_clr / 1000))

            weight_difference = capture_weight_ltr - challans_weight
            weight_difference_factor = weight_difference / challans_weight
            avg_fat_percent, avg_fat, avg_clr, avg_snf, avg_snf_percent, avg_temp, avg_acidity = 0, 0, 0, 0, 0, 0, 0
            avg_fat_percent_cc, avg_fat_cc, avg_clr_cc, avg_snf_cc, avg_snf_percent_cc, avg_temp_cc, avg_acidity_cc = 0, 0, 0, 0, 0, 0, 0
            vals_list = []
            adjustment_qty = []
            adjustment_qty = []
            for index, (comp, qc) in enumerate(zip(comps, compartment_qc)):
                if index == 0:
                    comp['adjusted_qty'] = comp['qty'] + weight_difference
                else:
                    comp['adjusted_qty'] = comp['qty']
                cc_fat = 0
                cc_clr = 0
                cc_snf = 0

                if comp['compartment'] == 'fc':
                    milk_unloading_line_id = rec.milk_unloading_line_ids.filtered(lambda x: x.compartment_fc)
                    if comp.get('challans'):
                        cc_fat += sum(
                            [ch.fat_chilling_percent / 100 * (ch.chamber_fc_quantity_ltr * (1 + ch.clr_chilling / 1000))
                             for ch in comp.get('challans')])
                        cc_clr += sum(
                            [ch.clr_chilling / 100 * (ch.chamber_fc_quantity_ltr * (1 + ch.clr_chilling / 1000)) for ch
                             in comp.get('challans')])
                        cc_snf += sum(
                            [ch.snf_chilling_percent / 100 * (ch.chamber_fc_quantity_ltr * (1 + ch.clr_chilling / 1000))
                             for ch in comp.get('challans')])
                elif comp['compartment'] == 'mc':
                    milk_unloading_line_id = rec.milk_unloading_line_ids.filtered(lambda x: x.compartment_mc)
                    if comp.get('challans'):
                        cc_fat += sum(
                            [ch.fat_chilling_percent / 100 * (ch.chamber_mc_quantity_ltr * (1 + ch.clr_chilling / 1000))
                             for ch in comp.get('challans')])
                        cc_clr += sum(
                            [ch.clr_chilling / 100 * (ch.chamber_mc_quantity_ltr * (1 + ch.clr_chilling / 1000)) for ch
                             in comp.get('challans')])
                        cc_snf += sum(
                            [ch.snf_chilling_percent / 100 * (ch.chamber_mc_quantity_ltr * (1 + ch.clr_chilling / 1000))
                             for ch in comp.get('challans')])
                else:
                    milk_unloading_line_id = rec.milk_unloading_line_ids.filtered(lambda x: x.compartment_rc)
                    if comp.get('challans'):
                        cc_fat += sum(
                            [ch.fat_chilling_percent / 100 * (ch.chamber_rc_quantity_ltr * (1 + ch.clr_chilling / 1000))
                             for ch in comp.get('challans')])
                        cc_clr += sum(
                            [ch.clr_chilling / 100 * (ch.chamber_rc_quantity_ltr * (1 + ch.clr_chilling / 1000)) for ch
                             in comp.get('challans')])
                        cc_snf += sum(
                            [ch.snf_chilling_percent / 100 * (ch.chamber_rc_quantity_ltr * (1 + ch.clr_chilling / 1000))
                             for ch in comp.get('challans')])

                challans = comp.get('challans')
                if not challans:
                    raise UserError(_("Challans cannot be found for compartment: %s") % comp['compartment'])

                vals = {
                    'tare_weight_id': rec.id,
                    'compartment_fc': comp['compartment'] == 'fc',
                    'compartment_mc': comp['compartment'] == 'mc',
                    'compartment_rc': comp['compartment'] == 'rc',

                    # --- QC Data ---
                    'factory_fat_percent': qc.get('fat', 0.0),
                    'factory_clr_percent': qc.get('clr', 0.0),
                    'factory_snf_percent': qc.get('snf', 0.0),
                    # Note: Your 'unloading.adjusted.values' model does not have fields
                    # for 'acidity' or 'temp'. You may want to add them to store all QC data.
                    # 'acidity': qc_data.get('acidity', 0.0),
                    # 'temp': qc_data.get('temp', 0.0),
                    'date': rec.unloading_id.unloading_date_time,
                    # --- Weight Data ---
                    'weight_ltr': comp.get('qty'),
                    'weight': comp.get('qty') * (1 + (qc.get('clr', 0.0) / 1000)),
                    'adjusted_factory_weight_lts': comp.get('adjusted_qty'),
                    'adjusted_factory_weight': comp.get('adjusted_qty') * (1 + (qc.get('clr', 0.0) / 1000)),
                    'cc_fat': cc_fat,
                    'cc_clr': cc_clr,
                    'cc_snf': cc_snf,
                    'cc_fat_percent': cc_fat / (comp.get('qty') * (1 + (qc.get('clr', 0.0) / 1000))) * 100,
                    'cc_snf_percent': cc_snf / (comp.get('qty') * (1 + (qc.get('clr', 0.0) / 1000))) * 100,
                    'cc_clr_percent': cc_clr / (comp.get('qty') * (1 + (qc.get('clr', 0.0) / 1000))),
                    # --- Calculated Fields ---
                    # Calculate fat_quantity = (fat_percentage / 100) * adjusted_weight_kg
                    'factory_fat': (qc.get('fat', 0.0) / 100.0) * comp.get('adjusted_qty') * (
                            1 + (qc.get('clr', 0.0) / 1000)),
                    'factory_snf': (qc.get('snf', 0.0) / 100.0) * comp.get('adjusted_qty') * (
                            1 + (qc.get('clr', 0.0) / 1000)),
                    'silo_id': milk_unloading_line_id.silo_id.id,
                }
                milk_unloading_line_id.unloaded_qty_kgs += comp.get('adjusted_qty') * (1 + (qc.get('clr', 0.0) / 1000))
                milk_unloading_line_id.is_weighted = True
                # Add the command to create a new record
                # (0, 0, vals) is the Odoo command to create and link a new record
                vals_list.append((0, 0, vals))
                # milk_unloading_line_id.silo_id._calculate_current_qc()
                # milk_unloading_line_id.silo_id.current_quantity += comp.get('adjusted_qty') * (1+(qc.get('clr', 0.0)/1000))
            if vals_list:
                # This command will delete all existing lines and add the new ones.
                # This prevents duplicates if the action is run more than once.
                rec.unloading_adjustment_ids = [(5, 0, 0)] + vals_list
                _logger.info(f"Successfully created {len(vals_list)} adjustment lines.")

            #     avg_fat_percent += (qc['fat'] * (comp['adjusted_qty'] * 1.027)) / capture_weight
            #     avg_fat += (qc['fat'] * (comp['adjusted_qty'] * comp['adjusted_qty'] * 1.027)) / capture_weight
            #     avg_clr += (qc['clr'] * (comp['adjusted_qty'] * 1.027)) / capture_weight
            #     avg_snf_percent += (qc['snf'] * (comp['adjusted_qty'] * 1.027)) / capture_weight
            #     avg_snf += (qc['snf'] * (comp['adjusted_qty'] * comp['adjusted_qty'] * 1.027)) / capture_weight
            #     avg_acidity += (qc['acidity'] * (comp['adjusted_qty'] * 1.027)) / capture_weight
            #     avg_temp += (qc['temp'] * (comp['adjusted_qty'] * 1.027)) / capture_weight
            #
            # for cmt in compartment_challans:
            #     avg_fat_cc += (cmt['challan'].fat_chilling_percent * cmt['cc_qty']) / challans_weight
            #     avg_clr_cc += (cmt['challan'].clr_chilling * cmt['cc_qty']) / challans_weight
            #     avg_snf_cc += (cmt['challan'].snf_chilling_percent * cmt['cc_qty']) / challans_weight
            #     avg_acidity_cc += (cmt['challan'].acidity_chilling * cmt['cc_qty']) / challans_weight
            #     avg_temp_cc += (cmt['challan'].factory_receiving_temp_c * cmt['cc_qty']) / challans_weight
            #     # comp['fat'] = comp['challan'] * (1 + weight_difference_factor)
            # unloading_silo_qc_line = self.env['unloading.qc.line'].sudo().create({
            #     'factory_fat_percent': avg_fat_percent,
            #     'factory_fat': avg_fat,
            #     'cc_fat': avg_fat_cc,
            #     'cc_fat_percent': avg_fat_percent_cc,
            #     'factory_snf_percent': avg_snf_percent,
            #     'cc_snf_percent': avg_snf_percent_cc,
            #     'factory_clr_percent': avg_clr,
            #     'cc_clr_percent': avg_clr_cc,
            #     'factory_temp': avg_temp,
            #     'cc_temp': avg_temp_cc,
            #     'factory_acidity': avg_acidity,
            #     'cc_acidity': avg_acidity_cc,
            #     'weight_kg': capture_weight,
            #     'weight_ltr': capture_weight_ltr,
            #     'silo_id': rec.milk_unloading_line_id.silo_id.id,
            #     'unloading_id': rec.milk_unloading_line_id.unloading_id.id,
            # })

            return vals_list

            # try:
            #     move_lines_out = []
            #     milk = self.env['product.product'].sudo().search([('is_milk', '=', True)], limit=1)
            #     if not milk:
            #         raise UserError(_("Milk product not found"))
            #     move_lines_out.append((0, 0, {
            #         'name': milk.display_name,
            #         'product_id': milk.id,
            #         'product_uom_qty': capture_weight,
            #         'location_id': self.env.company.milk_transit_location_id.id,
            #         'location_dest_id': rec.milk_unloading_line_id.silo_id.location_id.id,
            #         'company_id': rec.milk_unloading_line_id.silo_id.location_id.company_id.id
            #     }))
            #     picking_out = self.env['stock.picking'].sudo().create({
            #         'move_ids_without_package': move_lines_out,
            #         'picking_type_id': rec.milk_unloading_line_id.silo_id.location_id.warehouse_id.int_type_id.id,
            #         'location_id': self.env.company.milk_transit_location_id.id,
            #         'location_dest_id': rec.milk_unloading_line_id.silo_id.location_id.id,
            #         'origin': f'{rec.name}_{rec.id}',
            #         'company_id': rec.milk_unloading_line_id.silo_id.location_id.company_id.id
            #     })
            #     picking_out.sudo().button_validate()
            #     return picking_out, vals_list
            # except Exception as e:
            #     _logger.error(e)
            #     raise UserError(_(f"Error in silo transfer.Error:{e}"))

    def _calculate_challans_adjusted_weight(self):
        for rec in self:
            unloading_compartments = (('fc' if rec.compartment_fc else ''), ('mc' if rec.compartment_mc else ''), (
                'rc' if rec.compartment_rc else ''))
            compartment_challans, challans_weight, comp = rec._get_challans(unloading_compartments)
            compartment_qc, fac_avg_clr = rec._get_factory_quality(unloading_compartments)
            # challans_weight = sum(challans_weight for challans_weight in compartment_challans.values())
            capture_weight = rec.current_tare_weight - rec.weight_kgs
            ##capture_weight to liter
            # capture_weight_ltr = capture_weight / 1.027
            capture_weight_ltr = capture_weight / (1 + (fac_avg_clr / 1000))

            weight_difference = capture_weight_ltr - challans_weight
            weight_difference_factor = weight_difference / challans_weight
            # for challan in compartment_challans:
            #     challan['challan'].chamber_fc_quantity_ltr = challan['cc_qty'] * (1 + weight_difference_factor)
            #     challan['challan'].chamber_mc_quantity_ltr = challan['cc_qty'] * (1 + weight_difference_factor)
            #     challan['challan'].chamber_rc_quantity_ltr = challan['cc_qty'] * (1 + weight_difference_factor)
            #
            for challan in compartment_challans:
                challan['factory_qty'] = challan['cc_qty'] * (1 + weight_difference_factor)
            return compartment_challans

    def action_confirm_tare_weight(self):
        for rec in self:
            compartment_challans = rec._calculate_challans_adjusted_weight()
            rec._process_challans(compartment_challans)
            unloading_silo_qc_line = rec._calculate_silo_adjusted_weight()
            if rec.is_partial_unloading:
                rec.weight_management_id.trip_id.state = 'awaiting_unloading'
            else:
                rec.unloading_id.action_confirm_unload()
            # else:
            #     rec.weight_management_id.trip_id.state = 'awaiting_cip'
            # rec.milk_unloading_line_id.final_tare_weight = rec.weight_kgs
            rec._update_vehicle_occupancy(compartment_challans)
            res = super(InheritTareWeightManagement, rec).action_confirm_tare_weight()
            return res

    def _process_compartment_wise_challans(self, comp, weight_difference, challans_weight):
        self.ensure_one()
        adjustment_factor = weight_difference / challans_weight
        for compartments in comp:
            compartment_adjusted_qty = compartments['qty'] * adjustment_factor

            compartments['qty'] = compartments['qty'] * (1 + adjustment_factor)


class MilkUnloadingLine(models.Model):
    """
    Represents a single compartment being unloaded. It captures the
    tare weights before and after unloading for that specific compartment.
    """
    _name = 'milk.unloading.line'
    _description = 'Milk Unloading Line'
    _order = 'id asc'
    _inherit = ["mail.thread", "mail.activity.mixin"]

    unloading_id = fields.Many2one('milk.unloading', string="Unloading Record", ondelete='cascade', required=True)
    weight_management_id = fields.Many2one('weight.management', string='Weight Management',
                                           related='unloading_id.weight_management_id', store=True)
    weight_log_id = fields.Many2one('tare.weight.management', string='Tare Weight Log', readonly=True)
    # TODO: This should be linked to a compartment model or populated from the trip.

    # A simple character field is used here as a placeholder.
    compartment_fc = fields.Boolean(string="FC", default=False)
    compartment_mc = fields.Boolean(string="MC", default=False)
    compartment_rc = fields.Boolean(string="RC", default=False)
    is_fc_unloaded = fields.Boolean(string="Is FC Unloaded", related='unloading_id.is_fc_unloaded', store=True)
    is_mc_unloaded = fields.Boolean(string="Is MC Unloaded", related='unloading_id.is_mc_unloaded', store=True)
    is_rc_unloaded = fields.Boolean(string="Is RC Unloaded", related='unloading_id.is_rc_unloaded', store=True)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
        ('cancel', 'Cancel'),
    ], string='State', default='draft')
    is_weighted = fields.Boolean(string="Is Weighted", default=False)

    # @api.constrains('compartment_fc', 'compartment_mc', 'compartment_rc')
    def _validate_chambers(self):
        for rec in self:
            if rec.compartment_fc and rec.unloading_id.is_fc_unloaded:
                raise ValidationError(_("Cannot select FC. Already Unloaded"))
            if rec.compartment_mc and rec.unloading_id.is_mc_unloaded:
                raise ValidationError(_("Cannot select MC. Already Unloaded"))
            if rec.compartment_rc and rec.unloading_id.is_rc_unloaded:
                raise ValidationError(_("Cannot select RC. Already Unloaded"))

    silo_id = fields.Many2one('silo.management', string="Destination Silo", required=True, check_company=True)

    # Related fields to help the user choose a silo (Step 4.4.2)
    silo_capacity = fields.Float(string="Silo Capacity (Kgs)", compute='_compute_silo_info', store=True, readonly=False)
    silo_available_space = fields.Float(string="Silo Available Space (Kgs)", compute='_compute_silo_info', store=True,
                                        readonly=False)

    @api.depends('silo_id')
    def _compute_silo_info(self):
        for line in self:
            if line.silo_id:
                line.silo_capacity = line.silo_id.capacity_kgs if hasattr(line.silo_id, 'capacity_kgs') else 0.0
                line.silo_available_space = line.silo_id.available_space_kgs if hasattr(line.silo_id,
                                                                                        'available_space_kgs') else 0.0
            else:
                line.silo_capacity = 0.0
                line.silo_available_space = 0.0

    # Step 4.4.3: Tare weight before unloading this compartment
    initial_tare_weight = fields.Float(string="Current Tare Weight")
    # Step 4.4.4: Tare weight after unloading this compartment
    final_tare_weight = fields.Float(string="Tare Weight")

    unloaded_qty_kgs = fields.Float(string="Unloaded Qty (Kgs)")

    # def _compute_current_tare_weight(self):
    #     for rec in self:
    #         rec.initial_tare_weight = rec.weight_management_id.total_tare_weight if rec.weight_management_id.total_tare_weight else rec.weight_management_id.gross_weight

    def action_confirm_unloading(self):
        tare_weight_sudo = self.env['tare.weight.management'].sudo()
        for rec in self:
            rec._validate_chambers()
            if rec.compartment_fc:
                rec.unloading_id.is_fc_unloaded = True
            if rec.compartment_mc:
                rec.unloading_id.is_mc_unloaded = True
            if rec.compartment_rc:
                rec.unloading_id.is_rc_unloaded = True

            if rec.unloading_id.is_fully_unload:
                rec.unloading_id.state = 'done'

                rec.weight_management_id.is_fully_unloaded = True
                tare_weight_sudo.create({
                    'trip_id': rec.unloading_id.trip_id.id,
                    'weight_time': fields.Datetime.now(),
                    'unloading_id': rec.unloading_id.id,
                })
            if rec.unloading_id.is_partial_unload:
                rec.unloading_id.state = 'in_progress'
            rec.unloading_id.trip_id.state = 'awaiting_tare_weight'
            rec.state = 'confirm'

            ##create a tare weight record
            # rec.weight_log_id = rec.action_create_tare_weight()

    def action_create_tare_weight(self):
        self.ensure_one()
        draft_tare_weight = self.env['tare.weight.management'].create({
            'weight_management_id': self.weight_management_id.id,
            'current_tare_weight': self.initial_tare_weight,
            'weight_time': fields.Datetime.now(),
            'milk_unloading_line_id': self.id,
            'is_partial_unloading': self.unloading_id.is_partial_unload,
            'compartment_fc': self.compartment_fc,
            'compartment_mc': self.compartment_mc,
            'compartment_rc': self.compartment_rc,
        })
        return draft_tare_weight

    # def action_confirm_tare_weight(self):
    #     for rec in self:
    #         if rec.final_tare_weight > 0:
    #             rec.weight_log_id = rec.env['tare.weight.management'].create({
    #                 'weight_management_id': rec.weight_management_id.id,
    #                 'weight_kgs': rec.final_tare_weight,
    #                 'weight_time': fields.Datetime.now(),
    #             })
    #         else:
    #             rec.unloaded_qty_kgs = 0.0

    # @api.depends('initial_tare_weight', 'final_tare_weight')
    # def _compute_unloaded_qty(self):
    #     for line in self:
    #         if line.initial_tare_weight > 0 and line.final_tare_weight > 0:
    #             line.unloaded_qty_kgs = line.initial_tare_weight - line.final_tare_weight
    #         else:
    #             line.unloaded_qty_kgs = 0.0

    @api.constrains('initial_tare_weight', 'final_tare_weight')
    def _check_weights(self):
        for line in self:
            if line.final_tare_weight > line.initial_tare_weight:
                raise ValidationError(_("The 'Tare Weight (After)' cannot be greater than the 'Tare Weight (Before)'."))
