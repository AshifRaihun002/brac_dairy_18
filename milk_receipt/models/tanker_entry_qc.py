from odoo import models, fields, api
from odoo.exceptions import UserError

class TankerEntryQC(models.Model):
    _name = 'tanker.entry.qc'
    _description = 'Tanker Entry Quality Check Information'
    _rec_name = 'tanker_entry_id'

    tanker_entry_id = fields.Many2one('tanker.entry.in', string='Tanker Entry', required=True, ondelete='cascade')

    # Quality Control Fields
    qc_technician_id = fields.Many2one('res.users', string='QC Technician', tracking=True)
    chemist_name_id = fields.Char(string='Chemist Name', tracking=True)
    qc_purpose = fields.Selection([
        ('incoming', 'Incoming Milk Quality Check'),
        ('routine', 'Routine Quality Check'),
        ('complaint', 'Complaint Based Check'),
        ('random', 'Random Quality Check'),
        ('other', 'Other')
    ], string='QC Purpose', tracking=True)
    qc_datetime = fields.Datetime(string='QC Date/Time', tracking=True)
    qc_notes = fields.Text(string='QC Notes')

    # Quality Check Lines
    quality_check_line_ids = fields.One2many(
        'quality.check.custom.line', 'check_id',
        string='Quality Check Lines'
    )

    # Computed fields
    qc_status = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail'),
        ('pending', 'Pending')
    ], string='QC Status', compute='_compute_qc_status', store=True)

    @api.depends('quality_check_line_ids.state')
    def _compute_qc_status(self):
        for record in self:
            if not record.quality_check_line_ids:
                record.qc_status = 'pending'
            elif any(line.state == 'rejected' for line in record.quality_check_line_ids):
                record.qc_status = 'fail'
            else:
                record.qc_status = 'pass'

    def action_start_qc(self):
        self.ensure_one()
        if not self.tanker_entry_id.vehicle_id:
            raise UserError(_("No vehicle selected for this tanker entry."))

        # Create QC lines for each compartment type that has capacity
        existing_compartment_types = self.quality_check_line_ids.mapped('compartment_type')

        if self.tanker_entry_id.vehicle_id.fc_capacity > 0 and 'fc' not in existing_compartment_types:
            self.env['quality.check.custom.line'].create({
                'check_id': self.id,
                'compartment_type': 'fc',
                'seal': self.tanker_entry_id.vehicle_id.fc_current_lock_number or '',
            })

        if self.tanker_entry_id.vehicle_id.mc_capacity > 0 and 'mc' not in existing_compartment_types:
            self.env['quality.check.custom.line'].create({
                'check_id': self.id,
                'compartment_type': 'mc',
                'seal': self.tanker_entry_id.vehicle_id.mc_current_lock_number or '',
            })

        if self.tanker_entry_id.vehicle_id.rc_capacity > 0 and 'rc' not in existing_compartment_types:
            self.env['quality.check.custom.line'].create({
                'check_id': self.id,
                'compartment_type': 'rc',
                'seal': self.tanker_entry_id.vehicle_id.rc_current_lock_number or '',
            })

        return self.write({
            'qc_technician_id': self.env.user.id,
            'chemist_name_id': self.env.user.name,
            'qc_datetime': fields.Datetime.now(),
        })

    def action_complete_qc(self):
        self.ensure_one()
        if not self.quality_check_line_ids:
            raise UserError(_("No quality check lines found. Please add quality check data first."))

        if any(line.state != 'done' for line in self.quality_check_line_ids):
            raise UserError(_("Please complete all quality checks (mark as done) before submitting. All QC lines must be in 'done' state."))

        return self.tanker_entry_id.write({'state': 'qc_completed'})

    def action_reject_qc(self):
        self.ensure_one()
        return self.tanker_entry_id.write({
            'state': 'rejected',
            'qc_notes': _('QC Rejected by %s') % self.env.user.name
        })
