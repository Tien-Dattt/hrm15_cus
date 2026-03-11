# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import models, fields, api, _


class HrEmployee(models.Model):
    _inherit = 'hr.employee'
    
    # One2many to hr.leave (inverse of employee_id)
    leave_ids = fields.One2many(
        'hr.leave',
        'employee_id',
        string='Leaves',
        help='All leave requests for this employee'
    )
    
    # Leave balance history
    leave_balance_history_ids = fields.One2many(
        'hr.leave.balance.history',
        'employee_id',
        string='Leave Balance History'
    )
    
    # Computed fields
    total_leaves_taken_ytd = fields.Float(
        string='Total Leaves Taken (YTD)',
        compute='_compute_leave_statistics',
        store=True,
        help='Total leave days taken this year'
    )
    total_leaves_remaining = fields.Float(
        string='Total Leaves Remaining',
        compute='_compute_leave_statistics',
        store=True,
        help='Total leave days remaining across all types'
    )
    
    @api.depends('leave_ids.state', 'leave_ids.number_of_days', 'leave_ids.date_from')
    def _compute_leave_statistics(self):
        """Calculate leave statistics using read_group for performance"""
        if not self:
            return
        
        current_year = fields.Date.context_today(self).year
        
        # Query YTD leaves bằng read_group (1 query thay vì N queries)
        ytd_data = {}
        if self.ids:
            ytd_result = self.env['hr.leave'].read_group(
                domain=[
                    ('employee_id', 'in', self.ids),
                    ('state', '=', 'validate'),
                    ('date_from', '>=', f'{current_year}-01-01'),
                ],
                fields=['employee_id', 'number_of_days:sum'],
                groupby=['employee_id'],
                lazy=False
            )
            ytd_data = {r['employee_id'][0]: r['number_of_days'] for r in ytd_result}
        
        # Query allocations bằng read_group
        allocation_data = {}
        if self.ids:
            alloc_result = self.env['hr.leave.allocation'].read_group(
                domain=[
                    ('employee_id', 'in', self.ids),
                    ('state', '=', 'validate'),
                ],
                fields=['employee_id', 'number_of_days:sum'],
                groupby=['employee_id'],
                lazy=False
            )
            allocation_data = {r['employee_id'][0]: r['number_of_days'] for r in alloc_result}
        
        # Query total used bằng read_group (chỉ leaves có requires_allocation)
        used_data = {}
        if self.ids:
            used_result = self.env['hr.leave'].read_group(
                domain=[
                    ('employee_id', 'in', self.ids),
                    ('state', '=', 'validate'),
                    ('holiday_status_id.requires_allocation', '=', 'yes'),  # Chỉ tính leaves có quota
                ],
                fields=['employee_id', 'number_of_days:sum'],
                groupby=['employee_id'],
                lazy=False
            )
            used_data = {r['employee_id'][0]: r['number_of_days'] for r in used_result}
        
        # Assign values
        for employee in self:
            employee.total_leaves_taken_ytd = ytd_data.get(employee.id, 0.0)
            total_allocated = allocation_data.get(employee.id, 0.0)
            total_used = used_data.get(employee.id, 0.0)
            employee.total_leaves_remaining = total_allocated - total_used
