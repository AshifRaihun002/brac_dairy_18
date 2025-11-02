from odoo import fields, models, api, _
from odoo.exceptions import UserError, ValidationError
from datetime import datetime, timedelta


class QualityCheck(models.Model):
    _name = 'quality.check.custom'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = 'Quality Check'
    _rec_name = 'seq'
    _order = 'id desc'
    
    @api.model
    def _valid_field_parameter(self, field, name):
        # Allow 'states' parameter for quality_check_line_ids field
        if name == 'states' and field.name == 'quality_check_line_ids':
            return True
        return super()._valid_field_parameter(field, name)

    # Sequence field
    seq = fields.Char(string='QC ID', default='New', copy=False)

    # Link to Tanker Entry
    tanker_entry_id = fields.Many2one('tanker.entry.in', string='Tanker Entry', required=True, ondelete='cascade')

    # Quality Control Fields
    qc_technician_id = fields.Many2one('res.users', string='QC Technician', tracking=True)
    chemist_name_id = fields.Many2one('res.users', string='Chemist Name', tracking=True)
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
        string='Quality Check Lines', 
        states={'done': [('readonly', True)], 'cancelled': [('readonly', True)]}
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
        tanker = self.tanker_entry_id
        if not tanker.vehicle_id:
            raise UserError(_("No vehicle selected for this tanker entry."))

        # Create QC lines for each compartment type that has capacity
        existing_compartment_types = self.quality_check_line_ids.mapped('compartment_type')
        
        if tanker.vehicle_id.fc_capacity > 0 and 'fc' not in existing_compartment_types:
            self.env['quality.check.custom.line'].create({
                'check_id': self.id,
                'compartment_type': 'fc',
                'seal': tanker.vehicle_id.fc_current_lock_number or '',
            })
            
        if tanker.vehicle_id.mc_capacity > 0 and 'mc' not in existing_compartment_types:
            self.env['quality.check.custom.line'].create({
                'check_id': self.id,
                'compartment_type': 'mc',
                'seal': tanker.vehicle_id.mc_current_lock_number or '',
            })
            
        if tanker.vehicle_id.rc_capacity > 0 and 'rc' not in existing_compartment_types:
            self.env['quality.check.custom.line'].create({
                'check_id': self.id,
                'compartment_type': 'rc',
                'seal': tanker.vehicle_id.rc_current_lock_number or '',
            })
        
        return self.write({
            'state': 'qc_in_progress',
            'qc_technician_id': self.env.user.id,
            'chemist_name_id': self.env.user.id,
            'qc_datetime': fields.Datetime.now(),
        })
    
    def action_complete_qc(self):
        self.ensure_one()
        if not self.quality_check_line_ids:
            raise UserError(_("No quality check lines found. Please add quality check data first."))
            
        if any(line.state != 'done' for line in self.quality_check_line_ids):
            raise UserError(_("Please complete all quality checks (mark as done) before submitting. All QC lines must be in 'done' state."))
            
        return self.write({'state': 'qc_completed'})
    
    def action_reject_qc(self):
        self.ensure_one()
        return self.write({
            'state': 'rejected',
            'qc_notes': _('QC Rejected by %s') % self.env.user.name
        })

    # Status fields
    state = fields.Selection([
        ('draft', 'Draft'),
        ('qc_in_progress', 'QC In Progress'),
        ('qc_completed', 'QC Completed'),
        ('rejected', 'Rejected')
    ], string='Status', default='draft', tracking=True)

    @api.model_create_multi
    def create(self, val_lists):
        for vals in val_lists:
            if vals.get('seq', 'New') == 'New':
                vals['seq'] = self.env['ir.sequence'].next_by_code('quality.check.custom.sequence') or 'New'
        return super(QualityCheck, self).create(val_lists)


class QualityCheckLine(models.Model):
    _name = 'quality.check.custom.line'
    _description = 'Quality Check Line'
    _order = 'id desc'

    check_id = fields.Many2one('quality.check.custom', string='Quality Check', ondelete='cascade')
    compartment_type = fields.Selection([
        ('fc', 'First Chamber (FC)'),
        ('mc', 'Middle Chamber (MC)'),
        ('rc', 'Rear Chamber (RC)'),
    ], string='Compartment Type', required=True)
    seal = fields.Char(string='Seal No', required=True)
    mbrt = fields.Integer(string='MBRT (Min)')
    sp_gr = fields.Float(string='SP GR')
    factory_fat = fields.Float(string='FAT %')
    factory_clr = fields.Float(string='CLR')
    factory_snf = fields.Float(string='SNF %', compute='_compute_snf', store=True)
    factory_acidity = fields.Float(string='Acidity %')
    factory_alcohol = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail')
    ], string='Alcohol Test')
    factory_temp = fields.Float(string='Temp (°C)')
    factory_quantity = fields.Float(string='Qty (Ltr)')
    sample_date_time = fields.Datetime(string='Sample Date/Time', default=fields.Datetime.now)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Done'),
        ('rejected', 'Rejected')
    ], string='Status', default='draft')

    @api.depends('factory_fat', 'factory_clr')
    def _compute_snf(self):
        for rec in self:
            # Using the standard SNF calculation formula: SNF = (CLR/4) + (0.2 * FAT) + 0.36
            if rec.factory_clr and rec.factory_fat:
                rec.factory_snf = (rec.factory_clr / 4) + (0.2 * rec.factory_fat) + 0.36
            else:
                rec.factory_snf = 0.0

    @api.constrains('factory_fat', 'factory_snf', 'factory_temp')
    def _check_quality_parameters(self):
        for rec in self:
            if rec.factory_fat < 0 or rec.factory_fat > 100:
                raise ValidationError("FAT percentage must be between 0 and 100")
            if rec.factory_temp < 0 or rec.factory_temp > 100:
                raise ValidationError("Temperature must be between 0°C and 100°C")

    def action_confirm(self):
        self.ensure_one()
        if self.state == 'draft':
            self.write({'state': 'done'})
        return True

    def action_reject(self):
        self.ensure_one()
        if self.state == 'draft':
            self.write({'state': 'rejected'})
        return True
