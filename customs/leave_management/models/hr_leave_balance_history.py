# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import models, fields, api, _
from datetime import datetime, timedelta
import logging

_logger = logging.getLogger(__name__)


class HrLeaveBalanceHistory(models.Model):
    _name = 'hr.leave.balance.history'
    _description = 'Leave Balance History'
    _order = 'date desc, id desc'
    
    employee_id = fields.Many2one(
        'hr.employee',
        string='Employee',
        required=True,
        ondelete='cascade',
        index=True
    )
    leave_type_id = fields.Many2one(
        'hr.leave.type',
        string='Leave Type',
        required=True,
        index=True
    )
    leave_id = fields.Many2one(
        'hr.leave',
        string='Related Leave',
        ondelete='set null'
    )
    allocation_id = fields.Many2one(
        'hr.leave.allocation',
        string='Related Allocation',
        ondelete='set null'
    )
    change_type = fields.Selection([
        ('allocation', 'Allocation'),
        ('deduction', 'Deduction'),
        ('adjustment', 'Adjustment'),
    ], string='Change Type', required=True, index=True)
    
    days_changed = fields.Float(
        string='Days Changed',
        help='Positive for allocation, negative for deduction'
    )
    balance_before = fields.Float(string='Balance Before')
    balance_after = fields.Float(string='Balance After')
    date = fields.Date(
        string='Date',
        required=True,
        default=fields.Date.today,
        index=True
    )
    description = fields.Text(string='Description')
    user_id = fields.Many2one(
        'res.users',
        string='Done By',
        default=lambda self: self.env.user,
        readonly=True
    )
    
    # Active field for archiving instead of hard delete
    active = fields.Boolean(
        string='Active',
        default=True,
        help='Uncheck to archive this record instead of deleting'
    )
    
    @api.model
    def create(self, vals):
        """Calculate balance before and after on create
        
        NOTE: This creates a snapshot of balance at creation time,
        not at the leave/allocation date. For backdated entries,
        the balance calculation may not reflect the historical timeline.
        """
        if 'employee_id' in vals and 'leave_type_id' in vals:
            # Get current balance (snapshot at creation time)
            current_balance = self._get_current_balance(
                vals['employee_id'],
                vals['leave_type_id']
            )
            vals['balance_before'] = current_balance
            vals['balance_after'] = current_balance + vals.get('days_changed', 0)
        
        return super(HrLeaveBalanceHistory, self).create(vals)
    
    def _get_current_balance(self, employee_id, leave_type_id):
        """Get current leave balance for employee and leave type"""
        # Get total allocated
        allocations = self.env['hr.leave.allocation'].search([
            ('employee_id', '=', employee_id),
            ('holiday_status_id', '=', leave_type_id),
            ('state', '=', 'validate')
        ])
        total_allocated = sum(allocations.mapped('number_of_days'))
        
        # Get total used
        leaves = self.env['hr.leave'].search([
            ('employee_id', '=', employee_id),
            ('holiday_status_id', '=', leave_type_id),
            ('state', '=', 'validate')
        ])
        total_used = sum(leaves.mapped('number_of_days'))
        
        return total_allocated - total_used

    def cron_cleanup_old_balance_history(self):
        """Archive old balance history records instead of deleting them
        
        This preserves audit trail while keeping the active dataset manageable.
        Records older than 5 years are archived (active=False).
        """
        cutoff_date = datetime.now() - timedelta(days=365 * 5)
        old_records = self.search([
            ("date", "<", cutoff_date.date()),
            ("active", "=", True)  # Only archive active records
        ])
        if old_records:
            old_records.write({'active': False})
            _logger.info('Archived %d old balance history records older than %s', 
                        len(old_records), cutoff_date.date())
