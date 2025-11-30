from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class VehicleLogDelivery(models.Model):
    _inherit = 'fleet.vehicle.log'

    delivery_id = fields.Many2one('milk.transfer', string='Delivery')


class MilkDeliveryChallan(models.Model):
    _inherit = 'milk.transfer'

    vehicle_log_ids = fields.One2many('fleet.vehicle.log', 'delivery_id', string='Vehicle Log')
    allowed_trip_ids = fields.Many2many('fleet.trip', string='Available Trips', compute='_compute_allowed_trip_ids')
    trip_id = fields.Many2one('fleet.trip', string='Fleet')
    tanker_id = fields.Many2one('fleet.vehicle', string="Tanker", related='trip_id.vehicle_id', store=True)
    driver_id = fields.Many2one('hr.employee', string="Driver", related='tanker_id.bdfp_driver_id', store=True)
    chamber_fc_received_lock_no = fields.Char(string="Chamber FC Lock No", compute='_compute_chamber_lock_no',
                                              store=True)
    chamber_mc_received_lock_no = fields.Char(string="Chamber MC Lock No", compute='_compute_chamber_lock_no',
                                              store=True)
    chamber_rc_received_lock_no = fields.Char(string="Chamber RC Lock No", compute='_compute_chamber_lock_no',
                                              store=True)

    chamber_outlet_received_lock_no = fields.Char(string="Chamber Outlet Lock No", compute='_compute_chamber_lock_no',
                                         store=True)

    chamber_fc_remaining_quantity_ltr = fields.Float(string="Chamber FC Remaining Quantity (ltr)",
                                                     compute='_compute_chamber_is_partially_loaded')
    chamber_fc_is_partially_loaded = fields.Boolean(string="Chamber FC Partially Loaded",
                                                    compute='_compute_chamber_is_partially_loaded')
    chamber_fc_is_empty = fields.Boolean(string="Chamber FC Empty",
                                         compute='_compute_chamber_is_partially_loaded')
    chamber_fc_is_fully_loaded = fields.Boolean(string="Chamber FC Fully Loaded",
                                                compute='_compute_chamber_is_partially_loaded')
    chamber_mc_remaining_quantity_ltr = fields.Float(string="Chamber MC Remaining Quantity (ltr)",
                                                     compute='_compute_chamber_is_partially_loaded')
    chamber_mc_is_partially_loaded = fields.Boolean(string="Chamber MC Partially Loaded",
                                                    compute='_compute_chamber_is_partially_loaded')
    chamber_mc_is_empty = fields.Boolean(string="Chamber MC Empty",
                                            compute='_compute_chamber_is_partially_loaded')
    chamber_mc_is_fully_loaded = fields.Boolean(string="Chamber MC Fully Loaded",
                                                compute='_compute_chamber_is_partially_loaded')
    chamber_rc_remaining_quantity_ltr = fields.Float(string="Chamber RC Remaining Quantity (ltr)",
                                                     compute='_compute_chamber_is_partially_loaded')
    chamber_rc_is_partially_loaded = fields.Boolean(string="Chamber RC Partially Loaded",
                                                    compute='_compute_chamber_is_partially_loaded')
    chamber_rc_is_empty = fields.Boolean(string="Chamber RC Empty",
                                         compute='_compute_chamber_is_partially_loaded')
    chamber_rc_is_fully_loaded = fields.Boolean(string="Chamber RC Fully Loaded",
                                                compute='_compute_chamber_is_partially_loaded')

    # @api.constrains('chamber_fc_quantity_ltr', 'chamber_mc_quantity_ltr', 'chamber_rc_quantity_ltr')
    # def _check_chamber_quantity(self):
    #     for rec in self:
    #         if rec.chamber_fc_quantity_ltr + rec.chamber_fc_remaining_quantity_ltr > rec.tanker_id.fc_capacity:
    #             raise ValidationError(_("FC Occupancy Exceeded"))
    #         if rec.chamber_mc_quantity_ltr + rec.chamber_mc_remaining_quantity_ltr > rec.tanker_id.mc_capacity:
    #             raise ValidationError(_("MC Occupancy Exceeded"))
    #         if rec.chamber_rc_quantity_ltr + rec.chamber_rc_remaining_quantity_ltr > rec.tanker_id.rc_capacity:
    #             raise ValidationError(_("RC Occupancy Exceeded"))

    @api.depends('area_id')
    def _compute_allowed_trip_ids(self):
        trips = self.env['fleet.trip'].search([('state', '=', 'in_progress')])
        for rec in self:
            if rec.area_id:

                rec.allowed_trip_ids = trips.filtered(lambda x: rec.area_id.id in x.allowed_area_ids.ids)
            else:
                rec.allowed_trip_ids = False

    @api.depends('trip_id', 'tanker_id', 'chamber_fc_quantity_ltr', 'tanker_id.fc_remaining', 'chamber_mc_quantity_ltr',
                 'tanker_id.mc_remaining', 'chamber_rc_quantity_ltr', 'tanker_id.rc_remaining')
    def _compute_chamber_is_partially_loaded(self):
        for rec in self:
            rec.chamber_fc_remaining_quantity_ltr = rec.tanker_id.fc_remaining
            rec.chamber_mc_remaining_quantity_ltr = rec.tanker_id.mc_remaining
            rec.chamber_rc_remaining_quantity_ltr = rec.tanker_id.rc_remaining
            # if rec.tanker_id and  rec.chamber_fc_quantity_ltr+rec.chamber_fc_remaining_quantity_ltr>rec.tanker_id.fc_capacity:
            #     raise ValidationError(_("FC Occupancy Exceeded"))
            # if rec.tanker_id and rec.chamber_mc_quantity_ltr+rec.chamber_mc_remaining_quantity_ltr>rec.tanker_id.mc_capacity:
            #     raise ValidationError(_("MC Occupancy Exceeded"))
            # if rec.tanker_id and rec.chamber_rc_quantity_ltr+rec.chamber_rc_remaining_quantity_ltr>rec.tanker_id.rc_capacity:
            #     raise ValidationError(_("RC Occupancy Exceeded"))
            rec.chamber_rc_is_empty = rec.chamber_rc_remaining_quantity_ltr == rec.tanker_id.rc_capacity
            rec.chamber_mc_is_empty = rec.chamber_mc_remaining_quantity_ltr == rec.tanker_id.mc_capacity
            rec.chamber_fc_is_empty = rec.chamber_fc_remaining_quantity_ltr == rec.tanker_id.fc_capacity

            rec.chamber_fc_is_partially_loaded = rec.chamber_fc_quantity_ltr < rec.chamber_fc_remaining_quantity_ltr and not rec.chamber_fc_is_empty
            rec.chamber_fc_is_fully_loaded = rec.chamber_fc_quantity_ltr == rec.chamber_fc_remaining_quantity_ltr or rec.chamber_fc_remaining_quantity_ltr == 0
            rec.chamber_mc_is_partially_loaded = rec.chamber_mc_quantity_ltr < rec.chamber_mc_remaining_quantity_ltr and not rec.chamber_mc_is_empty
            rec.chamber_mc_is_fully_loaded = rec.chamber_mc_quantity_ltr == rec.chamber_mc_remaining_quantity_ltr or rec.chamber_mc_remaining_quantity_ltr == 0
            rec.chamber_rc_is_partially_loaded = rec.chamber_rc_quantity_ltr < rec.chamber_rc_remaining_quantity_ltr and not rec.chamber_rc_is_empty
            rec.chamber_rc_is_fully_loaded = rec.chamber_rc_quantity_ltr == rec.chamber_rc_remaining_quantity_ltr or rec.chamber_rc_remaining_quantity_ltr == 0


    @api.depends('tanker_id', 'tanker_id.fc_current_lock_number', 'tanker_id.mc_current_lock_number',
                 'tanker_id.rc_current_lock_number')
    def _compute_chamber_lock_no(self):
        for record in self:
            if record.tanker_id:
                if not record.chamber_fc_received_lock_no:
                    record.chamber_fc_received_lock_no = record.tanker_id.fc_current_lock_number
                if not record.chamber_mc_received_lock_no:
                    record.chamber_mc_received_lock_no = record.tanker_id.mc_current_lock_number
                if not record.chamber_rc_received_lock_no:
                    record.chamber_rc_received_lock_no = record.tanker_id.rc_current_lock_number
                if not record.chamber_outlet_received_lock_no:
                    record.chamber_outlet_received_lock_no = record.tanker_id.outlet_lock_number


    @api.depends('chamber_fc_sended_lock_no', 'chamber_mc_sended_lock_no', 'chamber_rc_sended_lock_no','chamber_outlet_lock_no')
    def _update_vehicle_chamber_lock_no(self):
        for record in self:
            if record.tanker_id:
                ##prev loc##
                record.tanker_id.fc_previous_lock_number = record.chamber_fc_received_lock_no
                record.tanker_id.mc_previous_lock_number = record.chamber_mc_received_lock_no
                record.tanker_id.rc_previous_lock_number = record.chamber_rc_received_lock_no
                record.tanker_id.outlet_lock_number_prev = record.chamber_outlet_received_lock_no

                ##current loc##
                record.tanker_id.fc_current_lock_number = record.chamber_fc_sended_lock_no
                record.tanker_id.mc_current_lock_number = record.chamber_mc_sended_lock_no
                record.tanker_id.rc_current_lock_number = record.chamber_rc_sended_lock_no
                record.tanker_id.outlet_lock_number = record.chamber_outlet_sended_lock_no
                if not record.chamber_fc_sended_lock_no:
                    record.tanker_id.fc_current_lock_number = record.chamber_fc_received_lock_no
                if not record.chamber_mc_sended_lock_no:
                    record.tanker_id.mc_current_lock_number = record.chamber_mc_received_lock_no
                if not record.chamber_rc_sended_lock_no:
                    record.tanker_id.rc_current_lock_number = record.chamber_rc_received_lock_no
                if not record.chamber_outlet_sended_lock_no:
                    record.tanker_id.outlet_lock_number = record.chamber_outlet_received_lock_no

    @api.depends('chamber_fc_quantity_ltr', 'chamber_mc_quantity_ltr', 'chamber_rc_quantity_ltr')
    def _update_tanker_occupancy(self):
        for record in self:
            if record.tanker_id:
                if record.tanker_id.fc_occupied + record.chamber_fc_quantity_ltr > record.tanker_id.fc_capacity:
                    raise ValidationError(_("FC Occupancy Exceeded"))
                if record.tanker_id.mc_occupied + record.chamber_mc_quantity_ltr > record.tanker_id.mc_capacity:
                    raise ValidationError(_("MC Occupancy Exceeded"))
                if record.tanker_id.rc_occupied + record.chamber_rc_quantity_ltr > record.tanker_id.rc_capacity:
                    raise ValidationError(_("RC Occupancy Exceeded"))
                record.tanker_id.fc_occupied += record.chamber_fc_quantity_ltr
                record.tanker_id.mc_occupied += record.chamber_mc_quantity_ltr
                record.tanker_id.rc_occupied += record.chamber_rc_quantity_ltr

    def _create_vehicle_log(self):
        log_sudo = self.env['fleet.vehicle.log'].sudo()
        for rec in self:
            in_log = log_sudo._create_trip_log(trip_id=rec.trip_id.id, company_id=rec.chilling_center_id.id,
                                               event_type='gate_in', time_stamp=rec.tanker_in_time,
                                               remarks=f'Automated Gate In at {rec.chilling_center_id.name}')
            out_log = log_sudo._create_trip_log(trip_id=rec.trip_id.id, company_id=rec.chilling_center_id.id,
                                                event_type='gate_out', time_stamp=rec.tanker_out_time,
                                                remarks=f'Automated Gate Out at {rec.chilling_center_id.name}')
            rec.vehicle_log_ids = [(6, 0, [in_log.id, out_log.id])]

    def _update_trip_requisition(self):
        for rec in self:
            # rec.trip_id.trip_requisition_ids = [(0,0,{{'requisition_id': rec.tanker_requisition_id.id}})]
            # if rec.trip_id.trip_requisition_ids:
            #     rec.trip_id.trip_requisition_ids = [(0, 0, {'requisition_id': rec.tanker_requisition_id.id})]
            #     # rec.trip_id.trip_requisition_ids = [(4, rec.tanker_requisition_id.id)]
            # else:
            rec.trip_id.trip_requisition_ids = [(0, 0, {'requisition_id': rec.tanker_requisition_id.id})]
            rec.tanker_requisition_id.visited_trip_ids = [(4, rec.trip_id.id)]
            rec.trip_id._onchange_trip_requisition_ids()
            rec.trip_id._generate_trip_stops_from_ccs()

    def _update_trip_stop(self):
        # for rec in self:
        #     to_stops = rec.trip_id.trip_stops.filtered(lambda x:x.to_company_id==rec.chilling_center_id)
        #     from_stops = rec.trip_id.trip_stops.filtered(lambda x:x.from_company_id==rec.chilling_center_id and x.to_company_id.is_chilling_center)
        #     all_stops = from_stops | to_stops
        #     for stop in all_stops:
        #         stop.is_visited = True
        #     rec.trip_id.current_position = rec.chilling_center_id
        #     if from_stops:
        #         rec.trip_id.next_position = from_stops.to_company_id
        #     else:
        #         rec.trip_id.next_position = False
        #         rec.trip_id.state = 'awaiting_gate_in'
        for rec in self:
            from_stops = rec.trip_id.trip_stops.filtered(
                lambda x: x.from_company_id == rec.chilling_center_id and x.to_company_id.is_chilling_center)
            to_stops = rec.trip_id.trip_stops.filtered(lambda x: x.to_company_id == rec.chilling_center_id)

            rec.trip_id.current_position = rec.chilling_center_id
            if to_stops:
                for stp in to_stops:
                    if stp.is_visited:
                        continue
                    stp.is_visited = True

    def action_create_stock_transfer(self):
        self.ensure_one()
        res = super().action_create_stock_transfer()
        if not self.trip_id:
            raise UserError("Trip is not selected")
        self._update_trip_requisition()
        self._create_vehicle_log()
        self._update_vehicle_chamber_lock_no()
        self._update_tanker_occupancy()
        self._update_trip_stop()
        return res


class DeliveryTrip(models.Model):
    _inherit = 'fleet.trip'

    milk_transfer_ids = fields.One2many('milk.transfer', 'trip_id', string='Milk Transfers')
    chilling_center_ids = fields.Many2many(
        'res.company',
        string='Chilling Center(s)',
        compute='_compute_trip_ccs',
        store=True
    )

    @api.depends('milk_transfer_ids.chilling_center_id')
    def _compute_trip_ccs(self):
        for trip in self:
            trip.chilling_center_ids = trip.milk_transfer_ids.mapped('chilling_center_id')