from odoo import models, fields, api, _
from odoo.exceptions import UserError


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    fat_snf_move_enabled = fields.Boolean(
        string="Track Fat/SNF",
        help="Enable this to track Fat and SNF movements for this product."
    )
    # Add default percentages to help pre-fill move lines
    default_fat_percentage = fields.Float(string="Default Fat %")
    default_snf_percentage = fields.Float(string="Default SNF %")


class InheritStockPicking(models.Model):
    _inherit = 'stock.picking'

    fat_snf_move_id = fields.Many2one('fat.snf.move', string='Fat SNF Move')


class InheritStockMove(models.Model):
    _inherit = 'stock.move'

    fat_snf_move_id = fields.Many2one('fat.snf.move', string='Fat SNF Move')
    has_fat_snf_move = fields.Boolean(string='Has Fat SNF Move')


class FatSnfMove(models.Model):
    _name = 'fat.snf.move'
    _description = 'Fat/SNF Move History'
    _order = 'date desc, id desc'

    stock_move_line_id = fields.Many2one(
        'stock.move.line',
        string='Stock Move Line',
        required=True,
        ondelete='cascade',
        index=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
    )
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        related='stock_move_line_id.product_id',
        store=True,
        index=True,
    )
    date = fields.Datetime(
        string='Date',
        related='stock_move_line_id.move_id.date',
        store=True,
        index=True,
    )
    reference = fields.Char(
        string='Reference',
        related='stock_move_line_id.move_id.reference',
        store=True,
    )
    origin = fields.Char(
        string='Source Document',
        related='stock_move_line_id.move_id.origin',
        store=True,
    )

    # Location data
    location_id = fields.Many2one(
        'stock.location',
        string='From',
        related='stock_move_line_id.location_id',
        store=True,
    )
    location_dest_id = fields.Many2one(
        'stock.location',
        string='To',
        related='stock_move_line_id.location_dest_id',
        store=True,
    )

    # Quantity changes
    quantity_kg_change = fields.Float(string='Quantity (kg)')
    fat_kg_change = fields.Float(string='Fat (kg)')
    snf_kg_change = fields.Float(string='SNF (kg)')

    # Resulting percentages
    fat_percentage = fields.Float(string='Fat %')
    snf_percentage = fields.Float(string='SNF %')

class FatSnfQuant(models.Model):
    _inherit = 'stock.quant'

    fat_snf_move_id = fields.Many2one('fat.snf.move', string='Fat SNF Move')


class StockFatSnfQuant(models.Model):
    _name = 'stock.fat.snf.quant'
    _description = 'Stock Fat/SNF Quant (Silo Content)'
    _rec_name = 'product_id'
    _order = 'location_id, product_id'

    product_id = fields.Many2one(
        'product.product',
        string='Product',
        ondelete='restrict',
        readonly=True,
        index=True,
    )
    location_id = fields.Many2one(
        'stock.location',
        string='Location',
        ondelete='restrict',
        readonly=True,
        index=True,
    )
    total_quantity_kg = fields.Float(
        string='Total Quantity (kg)',
        readonly=True,
        digits='Stock Weight',
    )
    total_fat_kg = fields.Float(
        string='Total Fat (kg)',
        readonly=True,
        digits='Stock Weight',
    )
    total_snf_kg = fields.Float(
        string='Total SNF (kg)',
        readonly=True,
        digits='Stock Weight',
    )

    current_fat_percentage = fields.Float(
        string='Current Fat %',
        compute='_compute_percentages',
        digits=(16, 4),
        store=True,
    )
    current_snf_percentage = fields.Float(
        string='Current SNF %',
        compute='_compute_percentages',
        digits=(16, 4),
        store=True,
    )

    _sql_constraints = [
        ('product_location_uniq', 'unique(product_id, location_id)',
         'A Fat/SNF Quant must be unique per product and location!')
    ]

    @api.depends('total_quantity_kg', 'total_fat_kg', 'total_snf_kg')
    def _compute_percentages(self):
        for quant in self:
            if quant.total_quantity_kg > 0:
                quant.current_fat_percentage = (quant.total_fat_kg / quant.total_quantity_kg) * 100
                quant.current_snf_percentage = (quant.total_snf_kg / quant.total_quantity_kg) * 100
            else:
                quant.current_fat_percentage = 0.0
                quant.current_snf_percentage = 0.0

    @api.model
    def _get_or_create_quant(self, product_id, location_id):
        """Helper to find or create a quant."""
        quant = self.search([
            ('product_id', '=', product_id),
            ('location_id', '=', location_id),
        ], limit=1)
        if not quant:
            quant = self.create({
                'product_id': product_id,
                'location_id': location_id,
                'total_quantity_kg': 0.0,
                'total_fat_kg': 0.0,
                'total_snf_kg': 0.0,
            })
        return quant

    @api.model
    def _update_quant(self, product_id, location_id, qty_kg, fat_kg, snf_kg):
        """
        Updates a quant by adding or removing quantities.
        :param product_id: int
        :param location_id: int
        :param qty_kg: float (positive for in, negative for out)
        :param fat_kg: float (positive for in, negative for out)
        :param snf_kg: float (positive for in, negative for out)
        """
        if not location_id:
            return

        quant = self._get_or_create_quant(product_id, location_id)

        new_qty = quant.total_quantity_kg + qty_kg
        new_fat = quant.total_fat_kg + fat_kg
        new_snf = quant.total_snf_kg + snf_kg

        # Check for over-consumption
        if new_qty < -0.001 or new_fat < -0.001 or new_snf < -0.001:
            raise UserError(_(
                "Stock quantity for product %(product)s in location %(location)s would become negative.\n"
                "Quantity: %(old_qty)s -> %(new_qty)s\n"
                "Fat: %(old_fat)s -> %(new_fat)s\n"
                "SNF: %(old_snf)s -> %(new_snf)s",
                product=quant.product_id.display_name,
                location=quant.location_id.display_name,
                old_qty=quant.total_quantity_kg, new_qty=new_qty,
                old_fat=quant.total_fat_kg, new_fat=new_fat,
                old_snf=quant.total_snf_kg, new_snf=new_snf
            ))

        quant.write({
            'total_quantity_kg': new_qty,
            'total_fat_kg': new_fat,
            'total_snf_kg': new_snf,
        })
        return quant
