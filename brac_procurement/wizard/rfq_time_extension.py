from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class RFQTimeExtensionWizard(models.TransientModel):
    _name = 'rfq.time.extension.wizard'
    _description = "RFQ time extension wizard"

    rfq_id = fields.Many2one(
        comodel_name='request.for.quotation',
        string="RFQ Reference No",
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )

    submission_date = fields.Datetime(string='submission Date')
    opening_date = fields.Datetime(string='Opening Date')
    proposal_submission_date = fields.Datetime(string='Proposed Submission Date')
    proposal_opening_date = fields.Datetime(string='Proposed Opening Date')

    # def action_time_extension(self):
    #     self.ensure_one()
    #     # Get the context and other required data
    #     context = self.env.context
    #     # Find the relevant RFQ record(s) to update, e.g., by using some domain or context
    #     rfq_record = self.env['request.for.quotation'].search([('id', '=', self.rfq_id.id)], limit=1)
    #
    #     if rfq_record:
    #         # Update the delivery schedule fields
    #         rfq_record.write({
    #             'tender_submission_date': self.submission_date,
    #             'tender_opening_date': self.opening_date,
    #         })

    def action_time_extension(self):
        self.ensure_one()
        # Get the context and other required data
        context = self.env.context

        # Find the relevant RFQ record(s) to update
        rfq_record = self.env['request.for.quotation'].search([('id', '=', self.rfq_id.id)], limit=1)

        if not rfq_record:
            raise ValidationError(_("RFQ not found!"))

        # Prepare values to update only if new data is provided
        values_to_update = {}

        # Check if submission_date is provided (not blank)
        if self.proposal_submission_date:
            values_to_update['tender_submission_date'] = self.proposal_submission_date

        # Check if opening_date is provided (not blank)
        if self.proposal_opening_date:
            values_to_update['tender_opening_date'] = self.proposal_opening_date

        # Update only if there's something to update
        if values_to_update:
            rfq_record.write(values_to_update)

        # update terms & condition
        rfq_record.update_terms_and_condition_template()
