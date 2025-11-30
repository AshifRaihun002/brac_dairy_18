from email.policy import default

from odoo import models, fields, api, _
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)


class MrpProduction(models.Model):
    _inherit = 'mrp.production'
    _order = 'id desc'

    batch_no = fields.Char(string="Batch No.")
    expire_date = fields.Date(string="Expire Date")
    production_plant = fields.Many2one("production.plant", string="Plant", required=True)
    transfer_lines = fields.One2many('production.transfer.line', 'production_id', string="Production Transfers")

    @api.onchange('production_plant')
    def change_locations(self):
        for rec in self:
            rec.location_src_id = rec.production_plant.source_location.id
            rec.location_dest_id = rec.production_plant.destination_location.id

    def check_quality(self):
        action = super().check_quality()

        # Only modify if it's the quality check wizard action
        if (action and action.get('res_model') == 'quality.check.wizard' and
                self.production_plant):

            # Ensure we have a proper context dictionary
            context = action.get('context', {})
            if isinstance(context, str):
                context = eval(context)

            # Update context with plant_id
            context.update({
                'default_plant_id': self.production_plant.id
            })
            action['context'] = context

        return action

class ProductionTransferLine(models.Model):
    _name = 'production.transfer.line'

    production_id = fields.Many2one('mrp.production', ondelete='cascade')
    transfer_plant = fields.Many2one('production.plant', string="Transfer Plant")
    quantity = fields.Float(default=0.0, string='Quantity')
    destination_location = fields.Many2one('stock.location', string='Destination Location')
    transfer_picking_id = fields.Many2one('stock.picking', string="Created Transfer", readonly=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('transferred', 'Transferred')
    ], string='Status', default='draft', readonly=True)

    @api.onchange('transfer_plant')
    def change_locations(self):
        for rec in self:
            rec.destination_location = rec.transfer_plant.source_location.id

    def action_create_transfer(self):
        """Create stock transfer for this transfer line"""
        self.ensure_one()

        if not self.quantity or self.quantity <= 0:
            raise UserError(_("Please enter a valid quantity greater than 0."))

        if not self.destination_location:
            raise UserError(_("Please select a destination location."))

        if not self.production_id.product_id:
            raise UserError(_("No product found in the manufacturing order."))

        if self.state == 'transferred':
            raise UserError(_("Transfer has already been created for this line."))

        # Ensure the manufacturing order has a procurement group
        if not self.production_id.procurement_group_id:
            self.production_id.procurement_group_id = self.env['procurement.group'].create({
                'name': self.production_id.name,
            })

        # Create stock picking with proper procurement group link
        picking_vals = {
            'picking_type_id': self.env.ref('stock.picking_type_internal').id,
            'location_id': self.production_id.location_src_id.id,
            'location_dest_id': self.destination_location.id,
            'origin': self.production_id.name,
            'scheduled_date': fields.Datetime.now(),
            'group_id': self.production_id.procurement_group_id.id,  # Link to MO's procurement group
            'move_ids': [(0, 0, {
                'name': self.production_id.product_id.name,
                'product_id': self.production_id.product_id.id,
                'product_uom': self.production_id.product_id.uom_id.id,
                'product_uom_qty': self.quantity,
                'quantity': self.quantity,
                'location_id': self.production_id.location_src_id.id,
                'location_dest_id': self.destination_location.id,
                'group_id': self.production_id.procurement_group_id.id,  # Link move to procurement group
                'raw_material_production_id': self.production_id.id,  # Link to MO
            })]
        }

        picking = self.env['stock.picking'].create(picking_vals)

        # Link the transfer line with the created picking
        self.write({
            'transfer_picking_id': picking.id,
            'state': 'transferred'
        })

        # Return action to show the created transfer
        return {
            'name': _('Stock Transfer'),
            'type': 'ir.actions.act_window',
            'res_model': 'stock.picking',
            'res_id': picking.id,
            'view_mode': 'form',
            'target': 'current',
        }



