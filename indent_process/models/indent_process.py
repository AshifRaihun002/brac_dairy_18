from datetime import datetime
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class IndentProcess(models.Model):
    _name = 'indent.process'
    _description = 'Indent Process'
    _order = 'id desc'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'approval.history.mixin']

    name = fields.Char(string='Indent Number', default="New", copy=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, tracking=True)
    state = fields.Selection([('draft', 'Draft'), ('approved', 'Approved'), ('cancel', 'Cancel')], string='Status', default='draft', tracking=True)
    requesting_user_id = fields.Many2one('hr.employee', string='Requisitioner', default=lambda self: self.env.user.employee_id, tracking=True)
    requesting_department_id = fields.Many2one(related="requesting_user_id.department_id", string='Requesting Department', tracking=True)
    indent_date = fields.Date(string='Indent Date', default=fields.Datetime.now, tracking=True)
    location_id = fields.Many2one('stock.location', string='Location', tracking=True)
    indent_ref = fields.Char(string='Indent Reference', tracking=True)
    indent_line_ids = fields.One2many('indent.line', 'indent_id', string='Indent Lines', tracking=True)
    approval_config_id = fields.Many2one(
        'approval.config', string='Approval', tracking=True,
        domain="[('approval_type', '=', 'in_pr'), ('company_id', '=', company_id)]"
    )
    stage_id = fields.Many2one(
        "approval.line", string="Approval Stage", copy=False, tracking=True,
        domain="[('config_id', '=', approval_config_id), ('config_id', '!=', False)]"
    )
    approval_history_ids = fields.One2many(
        'approval.history',
        'res_id',
        string="Approval History",
        domain=lambda self: [('res_model', '=', self._name), ('company_id', '=', self.company_id.id)],
    )

    def send_back_indent(self):
        """Open wizard to capture send-back note"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Send Back Note'),
            'res_model': 'send.back.wizard',
            'target': 'new',
            'view_mode': 'form',
            'view_type': 'form',
            'context': {
                'default_note': '',
                'active_id': self.id,
                'active_model': self._name
            },
        }


    def get_current_stage_sequence(self):
        """Return the sequence of the current stage."""
        self.ensure_one()
        return self.stage_id.sequence if self.stage_id else 0

    def approve_indent(self):
        """Approve Indent with stage flow and log history"""
        self.ensure_one()
        # Validation: Must have lines
        if not self.indent_line_ids:
            raise ValidationError(_("No Products Added to the Indent. Please Add Products to Proceed."))

        # Validation: Must have approval config
        if not self.approval_config_id:
            raise ValidationError(_("No Approval Config found. Please configure approval stages first."))

        current_stage_sequence = self.get_current_stage_sequence()

        # Find next stage
        next_stage = self.stage_id.get_next_stage(self.approval_config_id.id, current_stage_sequence, self.company_id.id)

        # Check user permission
        if next_stage and self.env.user not in self.stage_id.user_ids:
            raise UserError(_("You are not allowed to approve this stage."))

        if next_stage:
            self.write({'stage_id': next_stage.id, 'state': 'draft'})  # Keep state draft until final stage
        else:
            self.write({'stage_id': self.stage_id.id, 'state': 'approved'})  # Final approval

        # Log to generic approval history
        self._log_approval_history(
            action_type='authorized',
            stage_id=self.stage_id.id,
            to_stage_id=next_stage.id if next_stage else False,
            note=_("Approved by %s") % self.env.user.name
        )

    @api.onchange('approval_config_id')
    def onchange_approval_config_id(self):
        for rec in self:
            rec.stage_id = self.env["approval.line"].search([
                ('config_id', '=', rec.approval_config_id.id)
            ], limit=1).id


    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _("New")) == _("New"):
                requested_date = datetime.today().date()
                new_seq = self.env['ir.sequence'].next_by_code(self._name, requested_date) or '/'
                vals['name'] = new_seq
        return super(IndentProcess, self).create(vals_list)


class IndentLine(models.Model):
    _name = 'indent.line'
    _description = 'Indent Line'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    indent_id = fields.Many2one('indent.process', string='Indent', tracking=True)
    product_id = fields.Many2one('product.product', string='Product', tracking=True)
    product_specification = fields.Text(string='Product Specification', tracking=True)
    quantity = fields.Float(string='Quantity', tracking=True)
    product_uom = fields.Many2one('uom.uom', string='Unit', tracking=True)
    unit_price = fields.Float(string='Avg Unit Price', compute='_compute_available_quantity', tracking=True)
    available_quantity = fields.Float(string='Available Quantity', tracking=True)
    remarks = fields.Text(string='Remarks', tracking=True)

    @api.depends('product_id')
    def _compute_available_quantity(self):
        for record in self:
            record.unit_price = record.product_id.lst_price

    @api.onchange('product_id')
    def _available_quantity(self):
        for record in self:
            record.available_quantity = record.product_id.qty_available


class ApprovalLine(models.Model):
    _inherit = 'approval.config'

    approval_type = fields.Selection(selection_add=[('in_pr', 'Indent Process')], ondelete={'in_pr': 'set default'})

