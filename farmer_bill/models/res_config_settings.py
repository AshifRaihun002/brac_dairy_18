from odoo import models, fields, api, _


class ResCompany(models.Model):
    _inherit = 'res.company'

    minimum_absent_days = fields.Float(string="Minimum Absent Days", default=0)

    qty_spike_threshold = fields.Float(string="Maximum Spike Threshold (%)", default=100)
    qty_drop_threshold = fields.Float(string="Maximum Drop Threshold (%)", default=50)

    fat_spike_threshold = fields.Float(string="Max Fat Spike Threshold (%)", default=100)
    fat_drop_threshold = fields.Float(string="Max Fat Drop Threshold (%)", default=50)

    clr_spike_threshold = fields.Float(string="Max CLR Spike Threshold (%)", default=100)
    clr_drop_threshold = fields.Float(string="Max CLR Drop Threshold (%)", default=50)

    # carrying_cost = fields.Float(string="Carrying Cost", default=0)
    # commission = fields.Float(string="Commission", default=0)
    # milk_purchase_incentive = fields.Float(string="Milk Purchase Incentive", default=0)

    deduction_account_id = fields.Many2one('account.account', string="Deduction Account", check_company=True)
    addition_account_id = fields.Many2one('account.account', string="Addition Account", check_company=True)

    addition_deduction_journal_id = fields.Many2one('account.journal', string="Addition/Deduction Journal", check_company=True)
    producer_service_journal_id = fields.Many2one('account.journal', string="Producer Service Journal", check_company=True)
    producer_service_installment_journal_id = fields.Many2one('account.journal', string="Producer Service Installment Journal", check_company=True)



class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'


    minimum_absent_days = fields.Float(string="Minimum Absent Days", related='company_id.minimum_absent_days',
                                       readonly=False)
    qty_spike_threshold = fields.Float(related="company_id.qty_spike_threshold", readonly=False,
                                       string="Maximum Spike Threshold (%)")
    qty_drop_threshold = fields.Float(related="company_id.qty_drop_threshold", readonly=False,
                                      string="Maximum Drop Threshold (%)")

    fat_spike_threshold = fields.Float(related="company_id.fat_spike_threshold", readonly=False,
                                       string="Max Fat Spike Threshold (%)")
    fat_drop_threshold = fields.Float(related="company_id.fat_drop_threshold", readonly=False,
                                      string="Max Fat Drop Threshold (%)")

    clr_spike_threshold = fields.Float(related="company_id.clr_spike_threshold", readonly=False,
                                       string="Max CLR Spike Threshold (%)")
    clr_drop_threshold = fields.Float(related="company_id.clr_drop_threshold", readonly=False,
                                      string="Max CLR Drop Threshold (%)")

    # carrying_cost = fields.Float(related="company_id.carrying_cost", readonly=False, string="Carrying Cost")
    # commission = fields.Float(related="company_id.commission", readonly=False, string="Commission")
    # milk_purchase_incentive = fields.Float(related="company_id.milk_purchase_incentive", readonly=False,
    #                                        string="Milk Purchase Incentive")

    deduction_account_id = fields.Many2one(related="company_id.deduction_account_id", readonly=False,
                                           string="Deduction Account", check_company=True)
    addition_account_id = fields.Many2one(related="company_id.addition_account_id", readonly=False,
                                          string="Addition Account", check_company=True)

    addition_deduction_journal_id = fields.Many2one(related="company_id.addition_deduction_journal_id", readonly=False,
                                          string="Addition/Deduction Journal", check_company=True)

    producer_service_journal_id = fields.Many2one(related="company_id.producer_service_journal_id", readonly=False,
                                          string="Producer Service Journal", check_company=True)
    producer_service_installment_journal_id = fields.Many2one(related="company_id.producer_service_installment_journal_id",
                                                              readonly=False, string="Producer Service Installment Journal", check_company=True)

    ai_bill_incentive_account_id = fields.Many2one('account.account', string="AI Bill Incentive Account", check_company=True,
                                                   config_parameter='farmer_bill.ai_bill_incentive_account_id')


