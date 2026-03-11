# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import models, fields, api, _
from odoo.exceptions import UserError


class HrLeaveReportWizard(models.TransientModel):
    _name = 'hr.leave.report.wizard'
    _description = 'Leave Report Wizard'
    
    report_type = fields.Selection([
        ('summary', 'Leave Summary'),
        ('detail', 'Leave Detail'),
        ('balance', 'Leave Balance'),
    ], string='Report Type', required=True, default='summary')
    
    date_from = fields.Date(
        string='Date From',
        required=True,
        default=fields.Date.today
    )
    date_to = fields.Date(
        string='Date To',
        required=True,
        default=fields.Date.today
    )
    
    employee_ids = fields.Many2many(
        'hr.employee',
        string='Employees',
        help='Leave empty for all employees'
    )
    department_ids = fields.Many2many(
        'hr.department',
        string='Departments',
        help='Leave empty for all departments'
    )
    leave_type_ids = fields.Many2many(
        'hr.leave.type',
        string='Leave Types',
        help='Leave empty for all leave types'
    )
    state = fields.Selection([
        ('all', 'All'),
        ('draft', 'To Submit'),
        ('confirm', 'To Approve'),
        ('validate', 'Approved'),
        ('refuse', 'Refused'),
    ], string='Status', default='all')
    
    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        """Validate date range"""
        for wizard in self:
            if wizard.date_from > wizard.date_to:
                raise UserError(
                    _('Date From must be before Date To')
                )
    
    def action_generate_report(self):
        """Generate the selected report"""
        self.ensure_one()
        
        # Build domain with overlap logic
        domain = [
            ('date_from', '<=', self.date_to),      # Leave starts before or during period
            ('date_to', '>=', self.date_from),      # Leave ends after or during period
        ]
        
        if self.employee_ids:
            domain.append(('employee_id', 'in', self.employee_ids.ids))
        elif self.department_ids:
            employees = self.env['hr.employee'].search([
                ('department_id', 'in', self.department_ids.ids)
            ])
            domain.append(('employee_id', 'in', employees.ids))
        
        if self.leave_type_ids:
            domain.append(('holiday_status_id', 'in', self.leave_type_ids.ids))
        
        if self.state != 'all':
            domain.append(('state', '=', self.state))
        
        # Get data
        leaves = self.env['hr.leave'].search(domain)
        
        if not leaves:
            raise UserError(_('No data found for the selected criteria'))
        
        # Generate report based on type
        if self.report_type == 'summary':
            return self._generate_summary_report(leaves)
        elif self.report_type == 'detail':
            return self._generate_detail_report(leaves)
        elif self.report_type == 'balance':
            return self._generate_balance_report()
    
    def _generate_summary_report(self, leaves):
        """Generate summary report"""
        return {
            'type': 'ir.actions.act_window',
            'name': _('Leave Summary Report'),
            'res_model': 'hr.leave',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', leaves.ids)],
            'context': {
                'group_by': ['employee_id', 'holiday_status_id'],
            }
        }
    
    def _generate_detail_report(self, leaves):
        """Generate detail report"""
        return {
            'type': 'ir.actions.act_window',
            'name': _('Leave Detail Report'),
            'res_model': 'hr.leave',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', leaves.ids)],
        }
    
    def _generate_balance_report(self):
        """Generate balance report"""
        # Build domain for employees
        domain = []
        if self.employee_ids:
            domain.append(('id', 'in', self.employee_ids.ids))
        elif self.department_ids:
            domain.append(('department_id', 'in', self.department_ids.ids))
        
        employees = self.env['hr.employee'].search(domain)
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('Leave Balance Report'),
            'res_model': 'hr.employee',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', employees.ids)],
            'context': {
                'search_default_group_department': 1,
            }
        }
