from odoo import models, fields, api, _
from odoo.exceptions import UserError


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
    _description = 'Producer Survey Line'

    farmer_name = fields.Char(string="Farmer Name", required=True)
    village = fields.Char(string="Village", required=True)
    mobile_number = fields.Char(string="Mobile Number")
    cross_cow = fields.Integer(string="Cross Cow", default=0)
    local_cows = fields.Integer(string="Local Cows", default=0)
    heifer = fields.Integer(string="Heifer", default=0)
    calf = fields.Integer(string="Calf", default=0)
    total_cows = fields.Integer(string="Total Cows", compute='_compute_total_cows', store=True)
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

    @api.depends('cross_cow', 'local_cows', 'heifer', 'calf')
    def _compute_total_cows(self):
        for rec in self:
            rec.total_cows = rec.cross_cow + rec.local_cows + rec.heifer + rec.calf
