from datetime import datetime

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError


class SingleSourceREQ(models.Model):
    _name = 'single.source.req'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'analytic.mixin']
    _description = 'Single Source Requisition'
    _order = 'id desc'

    name = fields.Char(string='Reference', required=False, copy=False, tracking=True, readonly=False, default='/')
    initiator = fields.Many2one(
        comodel_name='hr.employee',
        string='Initiator',
        default=lambda self: self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1),
        auto_join=True, readonly=False, tracking=True
    )
    job_position = fields.Char(string='Job Position', related='initiator.job_title')
    department_name = fields.Many2one(
        'hr.department',
        string='Department',
        related='initiator.department_id',
    )
    estimated_commencement_date = fields.Date(
        string='Estimated Commencement Date',
        required=True, help='Estimated Date.'
    )
    estimated_delivery_date = fields.Date(
        string='Estimated Delivery Date',
        required=True, help='Estimated Delivery Date.'
    )
    supplier_id = fields.Many2one(
        comodel_name='res.partner', string='Proposed Supplier Name',
        required=True, tracking=True
    )
    brand_name = fields.Char(string='Brand')

    req_id = fields.Many2many(
        comodel_name='brac.purchase.requisition',
        string='Purchase Requisition', readonly=False, tracking=True
    )

    state = fields.Selection([
        ('draft', "Draft"),
        ('approval_pending', "Approval Pending"),
        ('receive', "Received"),
        ('done', "Approved"),
        ('cancel', "Cancel"),
    ], default='draft', string="State", tracking=True, required=True, readonly=True)

    stage_id = fields.Many2one(
        "approval.line",
        "Approval Stage",
        copy=False,
        tracking=True,
        domain="[('company_id', 'in', [company_id, False])]",
        default=lambda self: self.env["approval.line"].search(
            [('config_id.approval_type', '=', 'ss-dp')],
            order="sequence asc",
            limit=1,
        ),
    )
    is_user_approver = fields.Boolean(
        string='Is User Approver',
        compute='_compute_is_user_approver'
    )
    ss_approval_history_ids = fields.One2many(
        comodel_name='single.source.approval.history',
        inverse_name='ss_id',
        string="Approval History",
        copy=True, auto_join=True
    )
    basis_for_supplier_selection = fields.Html(string='Description', store=True)
    justification_document = fields.Html(string='Commentary Justification Details', store=True)
    remarks = fields.Text(translate=True)

    procurement_id = fields.Many2one(
        comodel_name='procurement.process',
        string='Procurement Process',
        ondelete='set null'
    )

    line_ids = fields.One2many(
        comodel_name='single.source.req.line', inverse_name='ss_id',
        string="SS-DP Line", copy=True, auto_join=True, tracking=True
    )
    justification_ids = fields.One2many(
        comodel_name='single.source.selection.reason', inverse_name='ss_id',
        string="Single Source Justification", copy=True, auto_join=True, tracking=True
    )

    single_source_template_id = fields.Many2one('ssdp.template', string="template_id", tracking=True)
    ss_justification_ids = fields.Many2many(
        'single.source.justification',
        string='Default Single source Justifications'
    )
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, tracking=True)

    def _get_default_department(self):
        employee = self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
        return employee.department_id.id if employee else False

    @api.model_create_multi
    def create(self, vals_list):
        # Process vals_list before creating records
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                requested_date = datetime.today().date()
                vals['name'] = self.env['ir.sequence'].next_by_code('single.source.req', requested_date) or '/'

        # Create the records
        ss_dp = super(SingleSourceREQ, self).create(vals_list)

        # Set procurement_id after creation
        for record in ss_dp:
            if record.procurement_id:
                record.procurement_id.ssdp_id = record.id

        return ss_dp

    @api.onchange('single_source_template_id')
    def update_description(self):
        """Method to extract placeholders, find corresponding field values, and replace them."""
        for record in self:
            template_string = record.single_source_template_id.single_source_template or ""
            template_data = record.single_source_template_id.justification_document or ""

            record.basis_for_supplier_selection = template_string
            record.justification_document = template_data

    @api.depends('stage_id.user_ids')
    def _compute_is_user_approver(self):
        for rec in self:
            is_erp_manager = False
            has_approval_access = self.env.user in rec.stage_id.user_ids

            # Check if the current user is in the 'erp_manager' group
            erp_manager_group = self.env.ref('base.group_erp_manager')
            if erp_manager_group and self.env.user in erp_manager_group.users:
                is_erp_manager = True

            rec.is_user_approver = has_approval_access or is_erp_manager

    def action_approval_cancel(self):
        for records in self:
            if records.state == 'done':
                raise ValidationError("You cannot cancel Approval Data in 'Done' stage")
            records.state = 'cancel'

    def confirm(self):
        for record in self:
            for line in record.line_ids:
                if line.price_unit <= 0:
                    raise ValidationError(
                        _("The product '%s' has a Price Unit less than or equal to zero. Please correct it.")
                        % line.product_id.display_name
                    )
            # If all price units are valid, change the state
            record.sudo().write({"state": "approval_pending"})

    def approve_ss(self):
        for record in self:
            # Validation: Check if there are any product lines in the requisition
            if not record.line_ids:
                raise ValidationError(
                    _("No products added to the Single Source Selection. Please add products to proceed."))

            # **New Price Validation**: Check if any product line has price_unit <= 0
            for line in record.line_ids:
                if line.price_unit <= 0:
                    raise ValidationError(
                        _("The product '%s' has a Price Unit less than or equal to zero. Please correct it.")
                        % line.product_id.display_name
                    )

            # Validation: Check if the approval config exists
            approval_config = self.env["approval.config"].search([("approval_type", "=", 'ss-dp')], limit=1)
            if not approval_config:
                raise ValidationError(_("No Approval Data Added to Approval Config. Please Add Data to Proceed."))

            current_stage_sequence = record.stage_id.sequence

            # Find the next stage based on the current stage's sequence
            next_stage = self.env['approval.line'].sudo().search(
                [
                    ('config_id', '=', approval_config.id),
                    ('sequence', '>', current_stage_sequence),
                ],
                order='sequence asc',  # Ensure it's ascending to get the immediate next stage
                limit=1
            )

            # Prepare history data
            history_data = {
                'action_type': 'authorized',
                'ss_id': record.id,
                'stage_id': record.stage_id.id,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now()
            }

            if next_stage and self.env.user in record.stage_id.user_ids:
                # Check if the next stage is the final stage
                final_stage = approval_config.approval_line_ids.filtered(lambda line: line.is_final())

                # If the next stage is the final stage, mark the requisition as done
                record.write({'stage_id': next_stage.id, 'state': 'approval_pending'})
                # record.line_ids.state = 'approval_pending'

                # Create the approval history record
                self.env['single.source.approval.history'].create(history_data)
            elif next_stage and self.env.user not in next_stage.user_ids:
                raise UserError("You are not allowed to approve this stage.")
            elif record.state == 'approval_pending':
                record.write({'state': 'done'})
                # record.line_ids.state = 'done'
                self.env['single.source.approval.history'].create(history_data)
            else:
                # If no next stage, raise an error (this should technically not happen)
                raise ValidationError(_("No Approval Remaining"))

    @api.onchange('req_id')
    def _onchange_req_id(self):
        if self.req_id:
            # Clear the existing line_ids
            self.line_ids = [(5, 0, 0)]

            new_lines = []

            # Iterate over each selected requisition in req_id
            for requisition in self.req_id:
                # Fetch the products from each Purchase Requisition (requisition.line_ids)
                for line in requisition.line_ids:
                    # Create new line_ids based on the purchase requisition's line products
                    new_line = {
                        'product_id': line.product_id.id,
                        'product_uom_qty': line.product_uom_qty,
                        'requisition_line_id': line.id,
                        'requisition_id': requisition.id,  # Use the current requisition's ID
                        'specification': line.specification,
                        'price_unit': line.price_unit,
                        # Add other fields if needed
                    }
                    new_lines.append((0, 0, new_line))

            # Update the line_ids with the accumulated new lines
            self.line_ids = new_lines

    def send_back_note(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Send Back Note'),
            'res_model': 'sent.back.wizard.ss',  # The wizard model name remains the same
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                # 'default_model_name': self._name,  # Pass the model name dynamically
                'ss_id': self.id,  # Pass the current record ID dynamically
            },
        }

    def po_generate(self):
        """Generate Purchase Order with send context
        Note:: Need to modify this function after understand this functionality
        """

        return {
            'type': 'ir.actions.act_window',
            'name': _('Generate Purchase Order'),
            'res_model': 'purchase.order',
            'target': 'current',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_partner_id': self.supplier_id.id,
                'default_partner_ref': self.brand_name,
                'default_procurement_method': 'dp-ss',
                # 'default_requisition_id': self.req_id.id,
                'default_order_line': [(0, 0, {
                    # 'lot_id': line.lot_id.id,
                    'requisition_id': self.req_id.id,
                    'requisition_line_id': line.requisition_line_id.id,
                    'product_id': line.product_id.id,
                    # 'specification': line.specification,
                    'product_qty': line.product_uom_qty,
                    'product_uom': line.uom_id.id,
                    'price_unit': line.price_unit,
                    'name': line.specification,
                }) for line in self.line_ids],
            }
        }


class SingleSourceREQLine(models.Model):
    _name = 'single.source.req.line'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'analytic.mixin']
    _description = 'Single Source REQ Line'

    ss_id = fields.Many2one(
        comodel_name='single.source.req',
        string="Single Source REQ",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )

    product_id = fields.Many2one('product.product', string='Product', required=True, ondelete='restrict')
    specification = fields.Text(string='Specification')
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', compute='_compute_uom_id', store=True)
    product_uom_qty = fields.Float(string='Quantity', required=True, tracking=True)
    price_unit = fields.Float(string='Unit Price', required=True, tracking=True)
    subtotal = fields.Float(string='Subtotal', compute='_compute_subtotal', store=True)
    requisition_line_id = fields.Many2one('brac.purchase.requisition.line', string='requisition line', tracking=True)
    requisition_id = fields.Many2one('brac.purchase.requisition', string='requisition', tracking=True)

    @api.depends('product_uom_qty', 'price_unit')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.product_uom_qty * line.price_unit

    # @api.depends('product_id')
    # def _compute_price_unit(self):
    #     for line in self:
    #         if line.product_id:
    #             line.price_unit = line.product_id.standard_price
    #         else:
    #             line.price_unit = 0.0

    @api.depends('product_id')
    def _compute_uom_id(self):
        for line in self:
            if line.product_id:
                line.uom_id = line.product_id.uom_id.id
            else:
                line.uom_id = False


class SingleSourceApproval(models.Model):
    _name = 'single.source.approval.history'
    _rec_name = 'ss_id'
    _description = 'Approval History'

    date = fields.Datetime('Date', default=fields.Datetime.now)
    stage_id = fields.Many2one('approval.line', string='Approval Stage')
    user_id = fields.Many2one('res.users', 'Action Taken By', default=lambda self: self.env.user)
    action_type = fields.Selection(
        [
            ('authorized', 'Authorized'),
            ('sent_back', 'Sent Back'),
            ('review', 'Review')
        ],
        required=True
    )
    ss_id = fields.Many2one(
        comodel_name='single.source.req',
        string="Single Source REQ",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )

    note = fields.Text('Note', translate=True)


class ApprovalLine(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(selection_add=[('ss-dp', 'SS-DP')], ondelete={'ss-dp': 'set default'})


class SingleSourceSelectionReason(models.Model):
    _name = 'single.source.selection.reason'
    _description = 'justification for Single Source Selection'

    selection_reason = fields.Boolean(string='Selected', default=False)
    name = fields.Char(string='justification Name')
    reason = fields.Text(string='justification criteria')

    ss_id = fields.Many2one(
        comodel_name='single.source.req',
        string="Single Source REQ",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )


class SingleSourceJustification(models.Model):
    _name = 'single.source.justification'
    _description = 'Single Source Justification'

    name = fields.Char(string='Justification Criteria')
