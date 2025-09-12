from odoo import fields, models, api


class MilkTransfer(models.Model):
    _name = 'milk.transfer'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = 'Milk Transfer'
    _rec_name =  'seq'
    _order = 'id desc'

    seq = fields.Char(
        string="Challan No",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: "New"
    )
    # TODO: Review sequence generation logic for 'seq' field to ensure uniqueness and handle concurrency issues.
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('seq', 'New') == 'New':
                vals['seq'] = self.env['ir.sequence'].next_by_code('milk.transfer') or 'New'
        return super(MilkTransfer, self).create(vals_list)
    
    def action_print_report(self):
        return self.env.ref('milk_delivery.action_milk_transfer_report').report_action(self)
    chilling_center_id = fields.Many2one(
        'res.company',
        string="Chilling Center",
        required=True,
        default=lambda self: self.env.company
    )
    tanker_requisition_id = fields.Many2one('milk.tanker.requisition', string="Tanker Requisition")
    tanker_id = fields.Many2one('fleet.vehicle', string="Tanker", required=True)
    driver_id = fields.Many2one('res.partner', string="Driver", required=True)
    tanker_in_time = fields.Datetime(string="Tanker In Time", required=True)
    tanker_out_time = fields.Datetime(string="Dispatch Time")
    tanker_load_time = fields.Float(string="Tanker Load Time (Hr)", compute='_compute_tanker_load_time', store=True)

    @api.depends('tanker_in_time', 'tanker_out_time')
    def _compute_tanker_load_time(self):
        for record in self:
            if record.tanker_in_time and record.tanker_out_time:
                delta = record.tanker_out_time - record.tanker_in_time
                record.tanker_load_time = delta.total_seconds() / 3600.0
            else:
                record.tanker_load_time = 0.0

    loading_temperature_c = fields.Float(string="Loading Temperature (°C)")

    # QC parameters
    alc_cob_chilling = fields.Float(string="Alc/Cob Chilling")
    alc_cob_factory = fields.Float(string="Alc/Cob Factory")

    clr_chilling = fields.Float(string="CLR Chilling")
    clr_factory = fields.Float(string="CLR Factory")

    factory_receiving_time = fields.Datetime(string="Factory Receiving Time")
    factory_receiving_temp_c = fields.Float(string="Factory Receiving Temperature (°C)")

    acidity_chilling = fields.Float(string="Acidity Chilling")
    acidity_factory = fields.Float(string="Acidity Factory")

    fat_chilling = fields.Float(string="Fat Chilling")
    fat_factory = fields.Float(string="Fat Factory")

    snf_chilling = fields.Float(string="SNF Chilling")
    snf_factory = fields.Float(string="SNF Factory")

    transfer_date = fields.Date(string="Date", required=True, default=fields.Date.context_today)

    chilling_center_qty_ltr = fields.Float(string="Chilling Center Qty (Ltr)")
    chilling_center_qty_kg = fields.Float(string="Chilling Center Qty (Kg)")

    factory_qty_ltr = fields.Float(string="Factory Qty (Ltr)")
    factory_qty_kg = fields.Float(string="Factory Qty (Kg)")

    # Milk Receiving Information
    milk_receiving_date = fields.Date(string="Milk Receive on Date", default=fields.Date.context_today)
    morning_shift_qty_ltr = fields.Float(string="Morning Shift Qty (Ltr)")
    evening_shift_qty_ltr = fields.Float(string="Evening Shift Qty (Ltr)")
    previous_stock_ltr = fields.Float(string="Previous Stock (Ltr)")
    total_available_qty_ltr = fields.Float(string="Total Available Qty (Ltr)",
                                           compute='_compute_total_available_qty_ltr')

    closing_stock_ltr = fields.Float(string="Closing Stock (Ltr)", compute='_compute_closing_stock_ltr')

    def _compute_closing_stock_ltr(self):
        for record in self:
            record.closing_stock_ltr = (record.total_available_qty_ltr or 0) - (record.chilling_center_qty_ltr or 0)

    # Tanker Loading Status

    def _compute_total_available_qty_ltr(self):
        for record in self:
            record.total_available_qty_ltr = (record.morning_shift_qty_ltr or 0) + (
                    record.evening_shift_qty_ltr or 0) + (record.previous_stock_ltr or 0)

    # Tanker Loading Status
    chamber_fc_quantity_ltr = fields.Float(string="Chamber FC Quantity (Ltr)")
    chamber_fc_is_partially_loaded = fields.Boolean(string="Chamber FC Partially Loaded")
    chamber_fc_is_fully_loaded = fields.Boolean(string="Chamber FC Fully Loaded")

    chamber_mc_quantity_ltr = fields.Float(string="Chamber MC Quantity (Ltr)")
    chamber_mc_is_partially_loaded = fields.Boolean(string="Chamber MC Partially Loaded")
    chamber_mc_is_fully_loaded = fields.Boolean(string="Chamber MC Fully Loaded")

    chamber_rc_quantity_ltr = fields.Float(string="Chamber RC Quantity (Ltr)")
    chamber_rc_is_partially_loaded = fields.Boolean(string="Chamber RC Partially Loaded")
    chamber_rc_is_fully_loaded = fields.Boolean(string="Chamber RC Fully Loaded")

    # Chamber Lock Number Information

    chamber_fc_received_lock_no = fields.Char(string="Chamber FC Lock No", compute='_compute_chamber_lock_no',
                                              store=True)
    chamber_mc_received_lock_no = fields.Char(string="Chamber MC Lock No", compute='_compute_chamber_lock_no',
                                              store=True)
    chamber_rc_received_lock_no = fields.Char(string="Chamber RC Lock No", compute='_compute_chamber_lock_no',
                                              store=True)

    def _compute_chamber_lock_no(self):
        for record in self:
            if record.tanker_id:
                record.chamber_fc_received_lock_no = record.tanker_id.chamber_fc_lock_no
                record.chamber_mc_received_lock_no = record.tanker_id.chamber_mc_lock_no
                record.chamber_rc_received_lock_no = record.tanker_id.chamber_rc_lock_no

    chamber_fc_sended_lock_no = fields.Char(string="Chamber FC Sent Lock No")
    chamber_mc_sended_lock_no = fields.Char(string="Chamber MC Sent Lock No")
    chamber_rc_sended_lock_no = fields.Char(string="Chamber RC Sent Lock No")

    @api.depends('chamber_fc_sended_lock_no', 'chamber_mc_sended_lock_no', 'chamber_rc_sended_lock_no')
    def _update_chamber_lock_no(self):
        for record in self:
            if record.tanker_id:
                # batch the changes into a single write call
                record.tanker_id.write({
                    'chamber_fc_lock_no': record.chamber_fc_sended_lock_no,
                    'chamber_mc_lock_no': record.chamber_mc_sended_lock_no,
                    'chamber_rc_lock_no': record.chamber_rc_sended_lock_no,
                })

    remarks = fields.Text(string="Remarks")
