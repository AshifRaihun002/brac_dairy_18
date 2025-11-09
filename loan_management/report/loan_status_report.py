from odoo import api, models, _
from odoo.exceptions import UserError


class StaffLoanReport(models.AbstractModel):
    _name = 'report.loan_management.staff_loan_status_template'
    _description = 'Staff Loan Status Report'

    @api.model
    def _get_report_values(self, docids, data=None):
        """
        This method is called when the report is generated.
        It fetches the data and passes it to the QWeb template.
        """
        # Get the staff.loan records
        docs = self.env['staff.loan'].browse(docids)

        # Get Head Office
        head_office = self.env['res.company'].sudo().search([
            ('is_head_office', '=', True)
        ], limit=1)

        if not head_office:
            raise UserError(_("No Head Office company found!"))

        # Build company address
        company_address = ', '.join(filter(None, [
            head_office.street,
            head_office.city,
            head_office.state_id.name if head_office.state_id else None,
            head_office.zip
        ]))

        # Prepare data for each loan
        loan_data = []
        for loan in docs:
            # Get adjusted installment lines sorted by due_date descending
            adjusted_lines = loan.staff_installment_line_ids.filtered(
                lambda l: l.status == 'adjusted'
            ).sorted(key=lambda r: r.due_date, reverse=True)

            # Get last adjusted line for principal outstanding and last collection date
            last_adjusted_line = adjusted_lines[:1] if adjusted_lines else False

            # Calculate principal outstanding
            if last_adjusted_line:
                principal_outstanding = last_adjusted_line.closing_principal
            else:
                principal_outstanding = loan.total_amount

            # Get last collection date
            last_collection_date = last_adjusted_line.due_date if last_adjusted_line else False

            # Determine current status
            if loan.state == 'disburse':
                current_status = 'INACTIVE'
            else:
                current_status = 'ACTIVE'

            loan_data.append({
                'loan': loan,
                'adjusted_lines': adjusted_lines,
                'principal_outstanding': principal_outstanding,
                'last_collection_date': last_collection_date,
                'current_status': current_status,
            })

        return {
            'doc_ids': docids,
            'doc_model': 'staff.loan',
            'docs': docs,
            'loan_data': loan_data,
            'head_office': head_office,
            'company_address': company_address,
        }