# -*- coding: utf-8 -*-
from email.policy import default

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class AccountMove(models.Model):
    _inherit = 'account.move'

    is_iou_settlement_move = fields.Boolean(string='Is IOU Settlement Move')
    iou_expense_id = fields.Many2one('hr.expense.sheet', string='IOU Expense Sheet')
    is_iou_move = fields.Boolean(string='Is IOU Move')


class IOUAdjustment(models.Model):
    _name = 'iou.adjustment'
    _description = 'IOU Adjustment'
    _order = 'adjustment_date desc'

    iou_request_id = fields.Many2one('iou.request', string='IOU Request', ondelete='cascade')
    expense_sheet_id = fields.Many2one('hr.expense.sheet', string='Expense Sheet', ondelete='cascade')
    adjustment_date = fields.Date(string='Adjustment Date', default=fields.Date.context_today, required=True)
    amount = fields.Float(string='Amount', required=True)
    reason = fields.Text(string='Reason')


class ReturnIOUWizard(models.TransientModel):
    _name = 'return.iou.wizard'
    _description = 'Return IOU Wizard'

    iou_id = fields.Many2one('iou.request', string='IOU Request', required=True)
    reason = fields.Text(string='Reason')
    date = fields.Date(string='Date', default=fields.Date.context_today, required=True)
    return_journal_id = fields.Many2one('account.journal', string='Return Journal',
                                        domain="[('type', 'in', ('bank', 'cash'))]", tracking=True)

    def action_return(self):
        for record in self:
            record.iou_id.action_return_remainig_amount(record.return_journal_id)


class FleetIOU(models.Model):
    """ Inherits the IOU model for Fleet workflow. """
    _inherit = 'iou.request'
    _rec_names_search = ['name', 'iou_remaining_amount']
    # The M2M to expense sheets is better handled via the adjustment lines.
    # We will use a computed field instead.
    settled_expense_sheet_ids = fields.Many2many(
        'hr.expense.sheet',
        string='Settled via Expense Sheets',
        compute='_compute_settled_sheets'
    )

    adjustment_line_ids = fields.One2many(
        'iou.adjustment', 'iou_request_id', string='IOU Adjustment Lines'
    )

    iou_adjustment_amount = fields.Float(
        string='Adjusted Amount',
        compute='_compute_iou_amounts',
        store=True,
    )
    iou_remaining_amount = fields.Float(
        string='Remaining Amount',
        compute='_compute_iou_amounts',
        help="The amount left to be settled.",
        store=True,
    )
    expense_sheet_count = fields.Integer(
        string='Expense Sheet Count',
        compute='_compute_expense_sheet_count',
    )
    returned_amount = fields.Float(string='Returned Amount', default=0.0)
    related_return_journal_entry_id = fields.Many2one('account.move', string='Return Journal Entry',
                                                      copy=False)
    return_journal_id = fields.Many2one('account.journal', string='Return Journal',
                                        domain="[('type', 'in', ('bank', 'cash'))]", tracking=True)

    @api.depends('settled_expense_sheet_ids')
    def _compute_expense_sheet_count(self):
        for record in self:
            record.expense_sheet_count = len(record.settled_expense_sheet_ids.ids)

    def _create_reverse_journal_entry(self, journal_id):
        self.ensure_one()
        if not journal_id:
            journal_id = self.payment_journal_id
        self.returned_amount = self.iou_remaining_amount
        move_vals = {
            'ref': self.name,
            'journal_id': journal_id.id,
            'date': fields.Date.context_today(self),
            'line_ids': [
                (0, 0, {'name': f'IOU Return for {self.employee_id.name}', 'account_id': self.iou_account_id.id,
                        'credit': self.returned_amount, 'debit': 0.0}),
                (0, 0, {'name': f'IOU Return for {self.employee_id.name}',
                        'account_id': journal_id.default_account_id.id, 'credit': 0.0,
                        'debit': self.returned_amount}),
            ],
        }
        move = self.env['account.move'].sudo().create(move_vals)
        move.action_post()
        return move

    def action_open_return_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Return IOU'),
            'res_model': 'return.iou.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_iou_id': self.id,
            },
        }

    def action_return_remainig_amount(self, journal_id):
        self.ensure_one()
        if not self.iou_account_id or not journal_id:
            raise UserError(_('Please select the IOU Advance Account and Payment Journal.'))

        journal_entry = self._create_reverse_journal_entry(journal_id)
        self.write({
            'disbursement_date': fields.Date.context_today(self),
            'related_return_journal_entry_id': journal_entry.id,
        })

    def action_view_expense_sheets(self):
        """
        This function is called when the 'Expense Sheets' smart button is clicked.
        It returns an action that displays the list of related expense sheets.
        """
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Expense Sheets Settled with this IOU'),
            'res_model': 'hr.expense.sheet',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.settled_expense_sheet_ids.ids)],
            'target': 'current',
        }

    # @api.depends('adjustment_line_ids.amount')
    # def _compute_display_name(self):
    #     for record in self:
    #         name = record.name
    #         if record.iou_remaining_amount:
    #             name = f"{name} ({record.iou_remaining_amount:.2f})"
    #         record.display_name = name
    @api.depends('adjustment_line_ids.amount', 'iou_adjustment_amount', 'iou_remaining_amount', 'requested_amount',
                 'returned_amount')
    def _compute_iou_amounts(self):
        for record in self:
            if record.adjustment_line_ids:
                adjusted = sum(record.adjustment_line_ids.mapped('amount'))
                record.iou_adjustment_amount = adjusted
                record.iou_remaining_amount = record.requested_amount - adjusted - record.returned_amount
            else:
                record.iou_adjustment_amount = 0.0
                record.iou_remaining_amount = record.requested_amount - record.returned_amount

    @api.depends('name', 'iou_remaining_amount')
    def _compute_display_name(self):
        for record in self:
            name_parts = [record.name or '']
            if record.iou_remaining_amount:
                name_parts.append(f"({record.iou_remaining_amount})")
            record.display_name = ' '.join(name_parts)

    def _compute_settled_sheets(self):
        for record in self:
            if record.adjustment_line_ids:
                record.settled_expense_sheet_ids = record.adjustment_line_ids.mapped('expense_sheet_id')
            else:
                record.settled_expense_sheet_ids = self.env['hr.expense.sheet']


class InheritFleetIncident(models.Model):
    _inherit = 'fleet.trip.incident'
    expense_sheet_id = fields.Many2one('hr.expense.sheet', string='Expense Sheet')

    def create_incident_expense_sheet(self):
        """
        Creates an incident expense sheet for the trip.
        """
        self.ensure_one()
        if self.expense_sheet_id:
            raise UserError(_("An incident expense sheet for this trip already exists."))
        # Create the draft expense sheet
        new_expense_sheet = self.env['hr.expense.sheet'].sudo().create({
            'name': f"Expense Sheet for {self.type} of Trip: {self.trip_id.name}",
            'expense_category_type': 'fleet',
            'employee_id': self.trip_id.driver_id.id,
            'incident_trip_id': self.trip_id.id,
            'incident_expense_type': self.type,
            'trip_incident_id': self.id,
            'accident_type': self.accident_type,
            'incident_type': self.incident_type,
        })
        self.expense_sheet_id = new_expense_sheet.id
        return {
            'name': 'Expense Sheet',
            'view_mode': 'form',
            'res_model': 'hr.expense.sheet',
            'res_id': new_expense_sheet.id,
            'type': 'ir.actions.act_window',
            'target': 'new',
        }


class HrExpenseSheet(models.Model):
    """
    Inherits the Expense Sheet model for Fleet workflow.
    (This is the code from the previous step)
    """
    _inherit = 'hr.expense.sheet'

    expense_category_type = fields.Selection(
        [('employee', 'Employee'), ('fleet', 'Fleet')],
        string='Expense Type', default='employee',
    )
    will_settle_with_iou = fields.Boolean(string='Will Settle with IOU', default=False)

    iou_available_amount = fields.Float(string="IOU Available Amount", compute='_compute_iou_available_amount')

    def _calculate_default_iou_adjustment_amount(self):
        for record in self:
            record.iou_adjustment_amount = min(record.total_amount, record.iou_available_amount)

    iou_adjustment_amount = fields.Float(string="IOU Adjustment Amount",
                                         default=_calculate_default_iou_adjustment_amount)

    @api.constrains('iou_adjustment_amount')
    def _check_iou_adjustment_amount(self):
        for record in self:
            if record.iou_adjustment_amount > record.iou_available_amount or record.iou_adjustment_amount > record.total_amount:
                raise ValidationError(
                    _("IOU Adjustment Amount cannot be greater than IOU Available Amount or Total Amount"))

    adjustment_date = fields.Date(string='Adjustment Date', default=fields.Date.context_today)

    trip_id = fields.Many2one('fleet.trip', string='Trip')
    trip_incident_id = fields.Many2one('fleet.trip.incident', string='Trip Incident')
    incident_expense_type = fields.Selection(
        [('trip', 'Trip'), ('accident', 'Accident'), ('incident', 'Incident')],
        string='Incident Expense Type', default='trip', store=True, readonly=True
    )
    incident_trip_id = fields.Many2one('fleet.trip', string='Incident Trip', readonly=True, store=True)
    accident_type = fields.Selection(
        [
            ('fatal', 'Fatal'),
            ('major', 'Major'),
            ('minor', 'Minor'),
        ],
        string="Accident Type",
        tracking=True,
        help="Specify if the incident was fatal or non-fatal.",
        readonly=True,
    )
    incident_type = fields.Selection(
        [
            ('major', 'Major'),
            ('minor', 'Minor'),
        ],
        string="Incident Type",
        tracking=True,
        help="Specify the type of incident if it's not an accident.",
        readonly=True,
    )
    related_iou_ids = fields.Many2many(
        'iou.request', string='Related IOUs',
        domain="[('employee_id', '=', employee_id)]"
    )
    iou_adjustment_ids = fields.One2many(
        'iou.adjustment', 'expense_sheet_id', string='IOU Adjustments'
    )
    iou_account_move_id = fields.Many2one('account.move', string='IOU Account Move')

    def action_view_iou_account_move(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Journal Entries',
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'domain': [('id', '=', self.iou_account_move_id.id)],
            'context': {'create': False, 'delete': False, 'edit': False},
        }

    @api.onchange('related_iou_ids')
    def _compute_iou_available_amount(self):
        for record in self:
            record.iou_available_amount = sum(record.related_iou_ids.mapped('iou_remaining_amount'))

    def _create_iou_adjustment_vals(self, iou_id, amount, reason):

        return {
            'iou_request_id': iou_id.id,
            'expense_sheet_id': self.id,
            'adjustment_date': self.adjustment_date,
            'amount': amount,
            'reason': reason,
        }

    def _do_approve(self):
        # self.amount = self.amount-self.iou_adjustment_amount
        res = super()._do_approve()
        for sheet in self:
            if sheet.payment_mode == 'company_account':
                if sheet.will_settle_with_iou:
                    iou_journal = sheet.payment_method_line_id.journal_id
                    iou_account = sheet.employee_id.iou_account_id
                    if not iou_journal or not iou_account:
                        raise UserError(_(
                            "Please configure the IOU Settlement Journal and IOU Clearing Account in the Accounting settings."
                        ))
                    payable_account_id = sheet._get_expense_account_destination()

                    move_vals = {
                        'ref': _(f'IOU Settlement for: {sheet.name}-{sheet.id}'),
                        'journal_id': iou_journal.id,
                        'date': sheet.accounting_date or fields.Date.today(),
                        'iou_expense_id': sheet.id,  # Link back to the sheet
                        'company_id': sheet.company_id.id,
                        'is_iou_settlement_move': True,
                        'line_ids': [
                            # Debit the payable account to reduce the amount owed to the employee.
                            (0, 0, {
                                'name': _('IOU Settlement : %s') % sheet.employee_id.name,
                                'account_id': payable_account_id,
                                'debit': sheet.iou_adjustment_amount,
                                'credit': 0.0,
                                'partner_id': sheet.employee_id.address_id.id,
                                'company_id': sheet.company_id.id,
                            }),
                            # Credit the IOU clearing account.
                            (0, 0, {
                                'name': _('IOU Settlement: %s') % sheet.employee_id.name,
                                'account_id': iou_account.id,
                                'debit': 0.0,
                                'credit': sheet.iou_adjustment_amount,
                                'partner_id': sheet.employee_id.address_id.id,
                                'company_id': sheet.company_id.id,
                            }),
                        ]
                    }

                    iou_move = self.env['account.move'].sudo().create(move_vals)
                    iou_move.action_post()
                    self.iou_account_move_id = iou_move.id
                    # while
                    amount_to_settle_iou = sheet.iou_adjustment_amount
                    for iou in sheet.related_iou_ids:
                        if amount_to_settle_iou >= iou.iou_remaining_amount:
                            iou_adjustment_vals = self._create_iou_adjustment_vals(iou, iou.iou_remaining_amount,
                                                                                   f'Settling expense {sheet.name}')
                            amount_to_settle_iou -= iou.iou_remaining_amount
                            if iou.iou_remaining_amount != 0:
                                self.env['iou.adjustment'].sudo().create(iou_adjustment_vals)
                                iou.write({'state': 'settled'})
                        elif amount_to_settle_iou < iou.iou_remaining_amount:
                            iou_adjustment_vals = self._create_iou_adjustment_vals(iou, amount_to_settle_iou,
                                                                                   f'Settling expense {sheet.name}')
                            if amount_to_settle_iou != 0:
                                self.env['iou.adjustment'].sudo().create(iou_adjustment_vals)
                            amount_to_settle_iou = 0
                        else:
                            raise UserError(_("Amount to settle IOU is greater than IOU remaining amount"))
        return res
        # @api.depends('iou_adjustment_ids')
        # def _compute_related_iou_ids(self):
        #     for record in self:
        #         record.related_iou_ids = record.iou_adjustment_ids.mapped('iou_request_id') if record.iou_adjustment_ids else self.env['iou.request']

        # @api.depends('iou_adjustment_ids')
        # def _compute_iou_adjusted_amount(self):
        #     for record in self:
        #         record.iou_adjustment_amount = sum(iou.requested_amount for iou in record.iou_adjustment_ids if record.iou_adjustment_ids)

    state = fields.Selection(selection_add=[('settled', 'Settled')], ondelete={'settled': 'set default'})
    settlement_date = fields.Date(string='Settlement Date', readonly=True)

    @api.onchange('trip_id')
    def _onchange_trip_id(self):
        if self.trip_id and self.trip_id.driver_id:
            # employee = self.env['hr.employee'].search([('address_home_id', '=', self.trip_id.driver_id.id)], limit=1)
            # self.employee_id = employee.id if employee else False
            self.employee_id = self.trip_id.driver_id.id
        else:
            self.employee_id = False

    def action_register_payment(self):
        res = super().action_register_payment()
        res['context']['default_employee_id'] = self.employee_id.id if self.employee_id else False

        return res


class TripExpenseHead(models.Model):
    """
    Main model to group expense heads under a single trip template/category.
    """
    _name = 'trip.expense.head'
    _description = 'Trip Expense Head'

    name = fields.Char(
        string='Name',
        required=True,
        help="The primary name for this group of expenses (e.g., 'Q4 Sales Conference', 'Standard US Travel')."
    )
    is_default = fields.Boolean("Is Default", default=False)

    @api.constrains("is_default")
    def _check_is_default(self):
        for record in self:
            if record.is_default:
                if self.search_count([('is_default', '=', True), ('id', '!=', record.id)]) > 0:
                    raise ValidationError(_("Only one trip expense head can be set as default."))

    description = fields.Text(
        string='Description',
        help="A brief explanation of what this expense group is for."
    )

    # This is the one-to-many relationship
    # 'head_id' is the corresponding Many2one field in the 'trip.expense.head.line' model
    line_ids = fields.One2many(
        'trip.expense.head.line',
        'head_id',
        string='Expense Lines',
        help="The individual expense lines associated with this head."
    )

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company
    )


class TripExpenseHeadLine(models.Model):
    """
    Represents a single line item category within a TripExpenseHead.
    """
    _name = 'trip.expense.head.line'
    _description = 'Trip Expense Head Line'
    _order = 'sequence, id'

    # This is the corresponding many-to-one field for the relationship
    head_id = fields.Many2one(
        'trip.expense.head',
        string='Head',
        required=True,
        ondelete='cascade',  # If the parent 'head' is deleted, delete these lines
        help="The trip expense head this line belongs to."
    )

    account_head_id = fields.Many2one(
        'account.account',
        string='Expense Account',
        required=True,
        ondelete='cascade',  # If the parent 'head' is deleted, delete these lines
        help="The trip expense head this line belongs to."
    )
    product_id = fields.Many2one(
        comodel_name='product.product',
        string="Category",
        tracking=True,
        check_company=True,
        domain=[('can_be_expensed', '=', True)],
        ondelete='restrict',
    )
    product_description = fields.Text(
        string='Product Description',
        help="A description of the product or service."
    )

    name = fields.Char(
        string='Name',
        required=True,
        help="The name of the specific expense category (e.g., 'Airfare', 'Lodging', 'Client Meals')."
    )
    description = fields.Text(
        string='Description',
        help="An optional description or policy note for this specific line (e.g., 'Economy Plus seating only')."
    )

    sequence = fields.Integer(string='Sequence', default=10)


class FleetTrip(models.Model):
    """
    Inherit FleetTrip to add the expense sheet creation logic.
    """
    _inherit = 'fleet.trip'

    expense_sheet_ids = fields.One2many('hr.expense.sheet', 'trip_id', string='Expense Sheets')
    expense_sheet_count = fields.Integer(
        compute='_compute_expense_sheet_count',
        string='Expense Sheet Count'
    )
    # incident_sheet_id = fields.Many2one('hr.expense.sheet', string='Incident Expense Sheet',readonly=True)
    # incident_sheet_ids = fields.One2many('hr.expense.sheet', 'incident_trip_id', string='Incident Expense Sheets')

    # def action_view_incident_expense_sheet(self):
    #     """
    #     Action to view the incident expense sheet.
    #     """
    #     self.ensure_one()
    #     return {
    #         'name': _('Incident Expense Sheet'),
    #         'view_mode': 'list,form',
    #         'res_model': 'hr.expense.sheet',
    #         'domain': [('incident_trip_id', '=', self.id)],
    #         'type': 'ir.actions.act_window',
    #         'context': {
    #             'create': False,
    #             'edit': False,
    #             'delete': False,
    #             'group_by': ['incident_expense_type'],  # Add fields to group by
    #         }
    #     }
    # def create_incident_expense_sheet(self):
    #     """
    #     Creates an incident expense sheet for the trip.
    #     """
    #     self.ensure_one()
    #     if self.incident_sheet_id:
    #         raise UserError(_("An incident expense sheet for this trip already exists."))
    #     # Create the draft expense sheet
    #     new_expense_sheet = self.env['hr.expense.sheet'].sudo().create({
    #         'name': f"Incident Expense Sheet for Trip: {self.name}",
    #         'employee_id': self.driver_id.id,
    #         'incident_trip_id': self.id,
    #     })
    #     self.incident_sheet_id = new_expense_sheet.id
    #     return {
    #         'name': 'Expense Sheet',
    #         'view_mode': 'form',
    #         'res_model': 'hr.expense.sheet',
    #         'res_id': new_expense_sheet.id,
    #         'type': 'ir.actions.act_window',
    #         'target': 'new',
    #     }
    @api.depends('expense_sheet_ids')
    def _compute_expense_sheet_count(self):
        """
        Calculates the number of expense sheets linked to this trip.
        """
        for trip in self:
            trip.expense_sheet_count = len(trip.expense_sheet_ids)

    def action_create_expense_sheet(self):
        """
        This method is called when the 'Create Expense Sheet' button is clicked.
        It now checks if an expense sheet already exists before creating a new one.
        """
        self.ensure_one()

        if self.expense_sheet_count > 0:
            raise UserError(_("An expense sheet for this trip already exists."))

        if not self.driver_id:
            raise UserError(_("A driver must be assigned to the trip to create an expense sheet."))
        default_expense_head = self.env['trip.expense.head'].search([('is_default', '=', True)], limit=1)
        if not default_expense_head:
            raise UserError(_("No default expense head found. Please create a default expense head."))

        # Create the draft expense sheet
        new_expense_sheet = self.env['hr.expense.sheet'].sudo().create({
            'name': f"Expense Sheet for Trip: {self.name}",
            'employee_id': self.driver_id.id,
            'trip_id': self.id,
            'expense_category_type': 'trip',
        })
        expense_lines_to_create = []
        for expense_head_line in default_expense_head.line_ids:
            expense_lines_to_create.append({
                'name': expense_head_line.name,
                'product_id': expense_head_line.product_id.id,
                'employee_id': self.driver_id.id,
                'company_id': self.env.company.id,
                'product_description': expense_head_line.product_description,
                'quantity': 1,
                'price_unit': 1,
                'currency_id': self.env.company.currency_id.id,
                'total_amount': 0,
                'sheet_id': new_expense_sheet.id,
                'account_id': expense_head_line.account_head_id.id,
            })

        # new_expense_sheet.sudo().write({'expense_line_ids': (0,0,expense_lines_to_create)})
        if expense_lines_to_create:
            # Create all expense lines in one batch
            self.env['hr.expense'].create(expense_lines_to_create)

        # Return an action to open the newly created expense sheet form view
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'hr.expense.sheet',
            'view_mode': 'form',
            'res_id': new_expense_sheet.id,
            'target': 'current',
        }

    def action_view_expense_sheets(self):
        """
        This method is called by the smart button.
        It now opens the single related expense sheet directly in form view.
        """
        self.ensure_one()
        if not self.expense_sheet_ids:
            return {
                'name': _('Trip Expense Sheet'),
                'type': 'ir.actions.act_window',
                'res_model': 'hr.expense.sheet',
                'view_mode': 'list,form',
                'domain': ['|', ('trip_id', '=', self.id), ('incident_trip_id', '=', self.id)],
                'context': {'create': False, 'edit': False, 'delete': False, 'group_by': ['incident_expense_type']},
                'target': 'current',
            }
        return {
            'name': _('Trip Expense Sheet'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.expense.sheet',
            'view_mode': 'form',
            'res_id': self.expense_sheet_ids[0].id,
            'target': 'current',
        }


class HrExpense(models.Model):
    """
    Inherits the single Expense model to add Fleet-specific fields.
    """
    _inherit = 'hr.expense'

    # This field mirrors the one on the expense report.
    expense_category_type = fields.Selection(
        string='Expense Type',
        related='sheet_id.expense_category_type',

    )
    payment_mode = fields.Selection(
        selection=[
            ('company_account', "Company"),
            ('own_account', "Employee (to reimburse)")

        ],
        string="Paid By",
        default='company_account',
        required=True,
        tracking=True,
    )

    # @api.constrains('sheet_id', 'expense_category_type')
    # def _check_sheet_expense_type(self):
    #     """
    #     Ensures that if an expense is added to a sheet,
    #     their types (Fleet/Employee) must match.
    #     """
    #     for expense in self:
    #         if expense.sheet_id and expense.sheet_id.expense_category_type != expense.expense_category_type:
    #             raise ValidationError(_(
    #                 "The expense type of this line ('%s') does not match the expense report's type ('%s')."
    #             ) % (expense.expense_category_type, expense.sheet_id.expense_category_type))
