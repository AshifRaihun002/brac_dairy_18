from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class SentBackWizardRfq(models.TransientModel):
    _name = 'sent.back.wizard.rfq'
    _description = 'Sent Back Wizard RFQ'

    note = fields.Text(string='Note')

    def send_back_rfq(self):
        rfq_id = self.env.context.get('active_id')
        rfq = self.env['request.for.quotation'].browse(rfq_id)
        if not rfq_id:
            raise ValidationError(_("No requisition associated with this record."))

        current_stage_sequence = rfq.stage_id.sequence

        # Find the previous stage in the same approval config
        previous_stage = self.env['approval.line'].sudo().search(
            [
                ('config_id', '=', rfq.stage_id.config_id.id),
                ('sequence', '<', current_stage_sequence),
            ], order='sequence desc', limit=1
        )

        if previous_stage:
            # Update the stage_id of the requisition to the previous stage

            # Log the send back action in approval history
            self.env['rfq.approval.history'].create({
                'action_type': 'sent_back',
                'rfq_id': rfq_id,
                'stage_id': rfq.stage_id.id,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now(),
                'note': self.note,
            })
            rfq.write({'stage_id': previous_stage.id})
        # elif previous_stage and self.env.user not in previous_stage.user_ids:
        #     raise UserError("You are not allowed to approve this stage.")
        # else:
        else:
            raise ValidationError(_("No previous stage found to send back."))

        note = fields.Text(string='Note')
        model_name = fields.Char(string='Model Name')  # New field to store the model name


class SentBackWizardFP(models.TransientModel):
    _name = 'sent.back.wizard.fp'
    _description = 'Sent Back Wizard FP'

    note = fields.Text(string='Note')

    def send_back_fp(self):
        fp_id = self.env.context.get('active_id')
        fp = self.env['framework.agreement'].browse(fp_id)
        if not fp_id:
            raise ValidationError(_("No requisition associated with this record."))

        current_stage_sequence = fp.stage_id.sequence

        # Find the previous stage in the same approval config
        previous_stage = self.env['approval.line'].sudo().search(
            [
                ('config_id', '=', fp.stage_id.config_id.id),
                ('sequence', '<', current_stage_sequence),
            ], order='sequence desc', limit=1
        )

        if previous_stage:
            # Update the stage_id of the requisition to the previous stage

            # Log the send back action in approval history
            self.env['fp.approval.history'].create({
                'action_type': 'sent_back',
                'fp_id': fp_id,
                'stage_id': fp.stage_id.id,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now(),
                'note': self.note,
            })
            fp.write({'stage_id': previous_stage.id})
        # elif previous_stage and self.env.user not in previous_stage.user_ids:
        #     raise UserError("You are not allowed to approve this stage.")
        else:
            raise ValidationError(_("No previous stage found to send back."))


class SentBackWizardSingleSource(models.TransientModel):
    _name = 'sent.back.wizard.ss'
    _description = 'Sent Back Wizard Single Source'


    note = fields.Text(string='Note')

    def send_back_ss(self):
        ss_id = self.env.context.get('active_id')
        ss_dp = self.env['single.source.req'].browse(ss_id)
        if not ss_id:
            raise ValidationError(_("No requisition associated with this record."))

        current_stage_sequence = ss_dp.stage_id.sequence

        # Find the previous stage in the same approval config
        previous_stage = self.env['approval.line'].sudo().search(
            [
                ('config_id', '=', ss_dp.stage_id.config_id.id),
                ('sequence', '<', current_stage_sequence),
            ], order = 'sequence desc', limit=1
        )

        if previous_stage:
            # Update the stage_id of the requisition to the previous stage

            # Log the send back action in approval history
            self.env['single.source.approval.history'].create({
                'action_type': 'sent_back',
                'ss_id': ss_id,
                'stage_id': ss_dp.stage_id.id,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now(),
                'note': self.note,
            })
            ss_dp.write({'stage_id': previous_stage.id})
        else:
            raise ValidationError(_("No previous stage found to send back."))


class SentBackWizardPurchase(models.TransientModel):
    _name = 'sent.back.wizard.po'
    _description = 'Sent Back Wizard Purchase'

    note = fields.Text(string='Note')

    def send_back_po(self):
        po_id = self.env.context.get('active_id')
        po = self.env['purchase.order'].browse(po_id)
        if not po_id:
            raise ValidationError(_("No requisition associated with this record."))

        current_stage_sequence = po.stage_id.sequence

        # Find the previous stage in the same approval config
        previous_stage = self.env['approval.line'].sudo().search(
            [
                ('config_id', '=', po.stage_id.config_id.id),
                ('sequence', '<', current_stage_sequence),
            ], order = 'sequence desc', limit=1
        )

        if previous_stage :
            # Update the stage_id of the requisition to the previous stage
            #     and self.env.user in previous_stage.user_ids
            # Log the send back action in approval history
            self.env['po.approval.history'].create({
                'action_type': 'sent_back',
                'po_id': po_id,
                'stage_id': po.stage_id.id,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now(),
                'note': self.note,
            })
            po.write({'stage_id': previous_stage.id})
        # elif previous_stage and self.env.user not in previous_stage.user_ids:
        #     raise UserError("You are not allowed to approve this stage.")
        else:
            raise ValidationError(_("No previous stage found to send back."))


class SentBackWizardInvoice(models.TransientModel):
    _name = 'sent.back.wizard.invoice'
    _description = 'Sent Back Wizard Invoice'

    note = fields.Text(string='Note')

    def send_back_invoice(self):
        invoice_id = self.env.context.get('active_id')
        invoice = self.env['account.move'].browse(invoice_id)
        if not invoice_id:
            raise ValidationError(_("No requisition associated with this record."))

        current_stage_sequence = invoice.stage_id.sequence

        # Find the previous stage in the same approval config
        previous_stage = self.env['approval.line'].sudo().search(
            [
                ('config_id', '=', invoice.stage_id.config_id.id),
                ('sequence', '<', current_stage_sequence),
            ], order = 'sequence desc', limit=1
        )

        if previous_stage:
            # Update the stage_id of the requisition to the previous stage

            # Log the send back action in approval history
            self.env['invoice.approval.history'].create({
                'action_type': 'sent_back',
                'invoice_id': invoice_id,
                'stage_id': invoice.stage_id.id,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now(),
                'note': self.note,
            })
            invoice.write({'stage_id': previous_stage.id})
        else:
            raise ValidationError(_("No previous stage found to send back."))


class SentBackWizardProcurementPlan(models.TransientModel):
    _name = 'sent.back.wizard.pplan'
    _description = 'Sent Back Wizard Procurement Plan'

    note = fields.Text(string='Note')

    def send_back_plan(self):
        pp_id = self.env.context.get('active_id')
        pplan = self.env['procurement.plan'].browse(pp_id)
        if not pp_id:
            raise ValidationError(_("No requisition associated with this record."))

        current_stage_sequence = pplan.stage_id.sequence

        # Find the previous stage in the same approval config
        previous_stage = self.env['approval.line'].sudo().search(
            [
                ('config_id', '=', pplan.stage_id.config_id.id),
                ('sequence', '<', current_stage_sequence),
            ], order = 'sequence desc', limit=1
        )

        if previous_stage:
            # Update the stage_id of the requisition to the previous stage

            # Log the send back action in approval history
            self.env['proplan.approval.history'].create({
                'action_type': 'sent_back',
                'plan_id': pp_id,
                'stage_id': pplan.stage_id.id,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now(),
                'note': self.note,
            })
            pplan.write({'stage_id': previous_stage.id})
        else:
            raise ValidationError(_("No previous stage found to send back."))

