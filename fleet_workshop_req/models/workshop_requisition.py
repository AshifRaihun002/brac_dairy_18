# -*- coding: utf-8 -*-

from odoo import models, fields, api


class WorkshopRequisition(models.Model):
    """
    Model to manage vehicle maintenance and repair requisitions.
    """
    _name = 'workshop.requisition'
    _description = 'Workshop Requisition'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name desc'

    # --- Field Definitions ---

    name = fields.Char(
        string='Requisition ID',
        required=True,
        copy=False,
        readonly=True,
        default='New'
    )

    vehicle_id = fields.Many2one(
        'fleet.vehicle',
        string='Vehicle',
        required=True,
        tracking=True
    )

    odometer = fields.Float(
        string='Current Odometer',
        required=True,
        tracking=True
    )

    requisition_date = fields.Date(
        string='Requisition Date',
        required=True,
        default=fields.Date.context_today,
        tracking=True
    )

    requested_by_id = fields.Many2one(
        'res.users',
        string='Requested By',
        readonly=True,
        default=lambda self: self.env.user
    )

    approved_by_id = fields.Many2one(
        'res.users',
        string='Approved By',
        readonly=True,
        copy=False
    )

    workshop_type = fields.Selection([
        ('internal', 'Internal'),
        ('external', 'External')
    ], string='Workshop Type', required=True, default='internal', tracking=True)

    workshop_id = fields.Many2one(
        'res.partner',
        string='Workshop',
        tracking=True
    )

    job_list_ids = fields.One2many(
        'workshop.job',
        'requisition_id',
        string='Job List'
    )

    reason = fields.Text(string='Reason / Description')

    # related_po_id = fields.Many2one(
    #     'purchase.order',
    #     string='Related Purchase Order',
    #     readonly=True,
    #     copy=False
    # )

    state = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('in_progress', 'In Progress'),
        ('done', 'Done'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', readonly=True, copy=False, tracking=True)

    # --- NEW: Computed fields for totals ---
    total_estimated_cost = fields.Float(
        string="Total Estimated Cost (Taka)",
        compute='_compute_totals',
        store=True,  # store=True allows you to search and sort based on this field
        readonly=True
    )

    total_estimated_time = fields.Float(
        string="Total Estimated Time (Hrs)",
        compute='_compute_totals',
        store=True,
        readonly=True
    )

    # --- NEW: Compute Method ---
    @api.depends('job_list_ids.estimated_cost', 'job_list_ids.estimated_time')
    def _compute_totals(self):
        """
        Calculates the total estimated cost and time from all job lines.
        """
        for requisition in self:
            total_cost = 0.0
            total_time = 0.0
            for job in requisition.job_list_ids:
                total_cost += job.estimated_cost
                total_time += job.estimated_time
            requisition.total_estimated_cost = total_cost
            requisition.total_estimated_time = total_time

    # --- Business Logic Methods (unchanged) ---
    @api.model_create_multi
    def create(self, val_lists):
        for vals in val_lists:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('workshop.sequence') or 'New'
        return super(WorkshopRequisition, self).create(val_lists)

    def action_submit_for_approval(self):
        self.write({'state': 'pending'})

    def action_approve(self):
        self.write({
            'state': 'approved',
            'approved_by_id': self.env.user.id
        })

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def action_reset_to_draft(self):
        self.write({'state': 'draft'})

    def action_create_order(self):
        self.ensure_one()
        if self.workshop_type == 'external':
            print("Creating Purchase Order...")
            self.write({'state': 'in_progress'})
        else:
            print("Creating Internal Maintenance Order...")
            self.write({'state': 'in_progress'})

    def action_mark_as_done(self):
        self.write({'state': 'done'})


class WorkshopJob(models.Model):
    """
    Model to store the individual jobs within a Workshop Requisition.
    """
    _name = 'workshop.job'
    _description = 'Workshop Job'

    requisition_id = fields.Many2one('workshop.requisition', string='Requisition', ondelete='cascade')

    name = fields.Char(string='Job Description', required=True)

    #TODO will be domain of service type or custom type product

    product_id = fields.Many2one('product.product', string='Spare Part / Service')

    quantity = fields.Float(string='Quantity', default=1.0)

    estimated_cost = fields.Float(string='Estimated Cost(Taka)')
    estimated_time = fields.Float(string='Estimated Time(Hrs)')

    actual_cost = fields.Float(string='Actual Cost')

    notes = fields.Text(string='Notes / Instructions')

    # --- NEW: State field related to the parent requisition ---
    # This automatically syncs the job line's state with the requisition's state.
    state = fields.Selection(
        related='requisition_id.state',
        string="Status",
        readonly=True,
        store=True
    )