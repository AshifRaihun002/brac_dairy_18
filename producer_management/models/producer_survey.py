from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import datetime, timedelta


class ProducerSurvey(models.Model):
    _name = 'producer.survey'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'image.mixin']
    _description = 'Producer Survey'
    _order = 'date desc, id desc'

    name = fields.Char(string="Survey Reference", required=True, tracking=True, copy=False, readonly=True,
                       default="New")
    society_manager_name = fields.Char(string="Society Manager Name", required=True, tracking=True)
    village = fields.Char(string="Village", tracking=True)
    chilling_center_id = fields.Many2one('res.company', string="Chilling Center", required=True, tracking=True,
                                         domain="[('is_chilling_center', '=', True)]", default=lambda self: self.env.company.id)
    chilling_center_code = fields.Char(string="Chilling Center Code", tracking=True,
                                       related='chilling_center_id.cc_code', store=True)
    area_id = fields.Many2one('area.area', string="Area", tracking=True, related='chilling_center_id.area_id',
                              store=True)
    region_id = fields.Many2one('region.region', string="Region", tracking=True, related='area_id.region_id',
                                store=True)
    producer_survey_line_ids = fields.One2many('producer.survey.line', 'survey_id', string="Producer Survey Lines")
    producer_registration_ids = fields.One2many('producer.registration', 'survey_id', string="Producer Registration")
    producer_registration_count = fields.Integer(string="Producer Registration Count", compute='_compute_registration_count',
                                                 store=True)

    has_active_registration = fields.Boolean(string="Has Active Registration",
                                             compute="_compute_has_active_registration", store=True, default=False)
    date = fields.Date(string="Survey Date", default=fields.Date.context_today, tracking=True)

    total_farmer = fields.Integer(string="Total Farmer", compute='_compute_total_summary', store=True)
    total_cross_cow = fields.Integer(string="Total Cross Cow", compute='_compute_total_summary', store=True)
    total_bull = fields.Integer(string="Total Bull", compute='_compute_total_summary', store=True)
    total_buffalo = fields.Integer(string="Total Buffalo", compute='_compute_total_summary', store=True)
    total_local_cows = fields.Integer(string="Total Local Cows", compute='_compute_total_summary', store=True)
    total_heifer = fields.Integer(string="Total Heifer", compute='_compute_total_summary', store=True)
    total_calf = fields.Integer(string="Total Calf", compute='_compute_total_summary', store=True)
    total_total_cattle = fields.Integer(string="Total Cattle", compute='_compute_total_summary', store=True)
    total_milking_cow = fields.Integer(string="Total Milking Cow", compute='_compute_total_summary', store=True)
    update_survey = fields.Boolean(string="Update Survey", default=False, compute='_compute_update_survey', Store=True)

    last_update_date = fields.Datetime(string="Last Update", default=fields.Datetime.now, tracking=True)

    def write(self, vals):
        vals['last_update_date'] = fields.Datetime.now()
        return super(ProducerSurvey, self).write(vals)

    @api.model
    def _cron_check_pending_updates(self):
        IrConfig = self.env['ir.config_parameter'].sudo()
        update_info_days = float(IrConfig.get_param('producer_management.update_info_days', 30))
        reminder_days = float(IrConfig.get_param('producer_management.notification_reminder_days', 5))

        today = fields.Date.context_today(self)
        deadline_date = today - timedelta(days=update_info_days)
        reminder_threshold_date = today - timedelta(days=update_info_days - reminder_days)

        surveys = self.sudo().search([
            ('last_update_date', '<=', reminder_threshold_date),
        ])

        mail_template = self.env.ref('producer_management.email_template_survey_update_reminder',
                                     raise_if_not_found=False)

        for survey in surveys:
            last_update = survey.last_update_date.date() if survey.last_update_date else None
            if last_update and (today - last_update).days < update_info_days:
                continue

            if mail_template:
                mail_template.sudo().send_mail(survey.id, force_send=True)

    @api.depends_context('uid')
    def _compute_update_survey(self):
        for rec in self:
            if rec.has_active_registration:
                rec.update_survey = self.env.user.has_group('producer_management.group_update_survey_info')
            else:
                rec.update_survey = True

    @api.depends('producer_survey_line_ids.farmer_name', 'producer_survey_line_ids.cross_cow', 'producer_survey_line_ids.total_bull',
                 'producer_survey_line_ids.total_buffalo', 'producer_survey_line_ids.local_cows', 'producer_survey_line_ids.heifer',
                 'producer_survey_line_ids.calf', 'producer_survey_line_ids.total_cows', 'producer_survey_line_ids.present_milking_cow')
    def _compute_total_summary(self):
        for rec in self:
            if rec.producer_survey_line_ids:
                rec.total_farmer = len(rec.producer_survey_line_ids)
                rec.total_cross_cow = sum(line.cross_cow for line in rec.producer_survey_line_ids)
                rec.total_bull = sum(line.total_bull for line in rec.producer_survey_line_ids)
                rec.total_buffalo = sum(line.total_buffalo for line in rec.producer_survey_line_ids)
                rec.total_local_cows = sum(line.local_cows for line in rec.producer_survey_line_ids)
                rec.total_heifer = sum(line.heifer for line in rec.producer_survey_line_ids)
                rec.total_calf = sum(line.calf for line in rec.producer_survey_line_ids)
                rec.total_total_cattle = sum(line.total_cows for line in rec.producer_survey_line_ids)
                rec.total_milking_cow = sum(line.present_milking_cow for line in rec.producer_survey_line_ids)
            else:
                rec.total_farmer = 0
                rec.total_cross_cow = 0
                rec.total_bull = 0
                rec.total_buffalo = 0
                rec.total_local_cows = 0
                rec.total_heifer = 0
                rec.total_calf = 0
                rec.total_total_cattle = 0
                rec.total_milking_cow = 0

    @api.depends('producer_registration_ids.state')
    def _compute_has_active_registration(self):
        for rec in self:
            rec.has_active_registration = any(
                reg.state != 'cancel' for reg in rec.producer_registration_ids
            )

    @api.depends('producer_registration_ids')
    def _compute_registration_count(self):
        for rec in self:
            rec.producer_registration_count = len(rec.producer_registration_ids) if rec.producer_registration_ids else 0

    def action_view_producer_registration(self):
        self.ensure_one()
        return {
            'name': "Producer Registration",
            'type': 'ir.actions.act_window',
            'res_model': 'producer.registration',
            'view_mode': 'list,form',
            'target': 'current',
            'domain': [('survey_id', '=', self.id)],
            'context': {
                'create': False,
                'delete': False
            }
        }

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('producer.survey') or _('New')
        return super(ProducerSurvey, self).create(vals_list)

    def action_create_registration(self):
        self.ensure_one()

        if self.has_active_registration:
            raise UserError(_("A registration already exists for this survey and is not cancelled!"))

        return {
            'name': "Producer Registration",
            'type': 'ir.actions.act_window',
            'res_model': 'producer.registration',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_producer_type': 'sm',
                'default_producer_name': self.society_manager_name,
                'default_company_id': self.chilling_center_id.id,
                'default_village': self.village,
                'default_survey_id': self.id,
            }
        }

    def unlink(self):
        for rec in self:
            if rec.has_active_registration or not self.env.user.has_group('base.group_erp_manager'):
                raise UserError(_("Cannot delete survey with active registration or you are not allowed to delete!"))

        return super(ProducerSurvey, self).unlink()


class ProducerSurveyLine(models.Model):
    _name = 'producer.survey.line'
    _order = 'sequence'
    _description = 'Producer Survey Line'

    farmer_name = fields.Char(string="Farmer Name", required=True)
    date = fields.Date(string="Date", default=fields.Date.context_today)
    village = fields.Char(string="Village", required=True)
    mobile_number = fields.Char(string="Mobile Number")
    cross_cow = fields.Integer(string="Cross Cow", default=0)
    total_bull = fields.Integer(string="Total Bull", default=0)
    total_buffalo = fields.Integer(string="Total Buffalo", default=0)
    local_cows = fields.Integer(string="Local Cows", default=0)
    heifer = fields.Integer(string="Heifer", default=0)
    calf = fields.Integer(string="Calf", default=0)
    total_cows = fields.Integer(string="Total Cattle", compute='_compute_total_cows', store=True)
    present_milking_cow = fields.Integer(string="Present Milking Cow")
    present_daily_milk_production = fields.Float(string="Present Daily Milk Production (Ltr)")
    brac_sale = fields.Float(string="BRAC Sale (Ltr)")
    milk_vita_sale = fields.Float(string="Milk Vita Sale (Ltr)")
    pran_sale = fields.Float(string="Pran Sale (Ltr)")
    akij_sale = fields.Float(string="Akij Sale (Ltr)")
    local_sale = fields.Float(string="Local Sale (Ltr)")
    other_sale = fields.Float(string="Other Sale (Ltr)")
    daily_consume = fields.Float(string="Daily Consume (Ltr)")
    avg_getting_price_per_ltr = fields.Float(string="Average Getting Price Per Ltr")
    distance_of_chilling_center = fields.Float(string="Distance of Chilling Center (Km)")
    remarks = fields.Text(string="Remarks")
    survey_id = fields.Many2one('producer.survey', string="Survey", ondelete='cascade')
    sequence = fields.Integer(string="Serial No", default=1)

    @api.depends('cross_cow', 'local_cows', 'heifer', 'calf', 'total_bull', 'total_buffalo')
    def _compute_total_cows(self):
        for rec in self:
            rec.total_cows = rec.cross_cow + rec.local_cows + rec.heifer + rec.calf + rec.total_bull + rec.total_buffalo

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('survey_id'):
                survey = self.env['producer.survey'].browse(vals['survey_id'])
                if survey and survey.producer_survey_line_ids:
                    max_seq = max(survey.producer_survey_line_ids.mapped('sequence'))
                    vals['sequence'] = max_seq + 1
                else:
                    vals['sequence'] = 1
            else:
                vals['sequence'] = 1

        return super().create(vals_list)
