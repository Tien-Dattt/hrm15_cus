# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.tests import TransactionCase, tagged
from datetime import datetime, timedelta


@tagged('post_install', '-at_install', 'student_leave')
class TestHrLeaveBalanceHistory(TransactionCase):
    
    def setUp(self):
        super(TestHrLeaveBalanceHistory, self).setUp()
        
        self.employee = self.env['hr.employee'].create({
            'name': 'Test Employee',
        })
        
        self.leave_type = self.env['hr.leave.type'].create({
            'name': 'Annual Leave',
            'requires_allocation': 'yes',
        })
        
        self.allocation = self.env['hr.leave.allocation'].create({
            'name': 'Initial Allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'number_of_days': 20,
            'state': 'validate',
        })
    
    def test_balance_history_creation(self):
        """Test balance history is created"""
        history = self.env['hr.leave.balance.history'].search([
            ('employee_id', '=', self.employee.id),
            ('leave_type_id', '=', self.leave_type.id),
        ])
        
        # Should have one record from allocation
        self.assertGreaterEqual(len(history), 1)
    
    def test_balance_history_allocation_type(self):
        """Test balance history for allocation"""
        history = self.env['hr.leave.balance.history'].search([
            ('employee_id', '=', self.employee.id),
            ('allocation_id', '=', self.allocation.id),
        ], limit=1)
        
        self.assertEqual(history.change_type, 'allocation')
        self.assertEqual(history.days_changed, 20)
        self.assertGreaterEqual(history.balance_after, 20)
    
    def test_balance_history_deduction_type(self):
        """Test balance history for leave deduction"""
        # Create and approve leave
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        leave.action_approve()
        
        # Check deduction history
        history = self.env['hr.leave.balance.history'].search([
            ('employee_id', '=', self.employee.id),
            ('leave_id', '=', leave.id),
        ])
        
        self.assertEqual(len(history), 1)
        self.assertEqual(history.change_type, 'deduction')
        self.assertLess(history.days_changed, 0)
    
    def test_balance_calculation(self):
        """Test balance before and after calculation"""
        # Create leave
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=3),
        })
        leave.action_approve()
        
        # Get history
        history = self.env['hr.leave.balance.history'].search([
            ('employee_id', '=', self.employee.id),
            ('leave_id', '=', leave.id),
        ])
        
        # Balance after should be balance before + days changed
        self.assertEqual(
            history.balance_after,
            history.balance_before + history.days_changed
        )
    
    def test_balance_history_ordering(self):
        """Test balance history is ordered by date desc"""
        # Create multiple leaves
        for i in range(3):
            leave = self.env['hr.leave'].create({
                'name': f'Leave {i}',
                'employee_id': self.employee.id,
                'holiday_status_id': self.leave_type.id,
                'date_from': datetime.now() + timedelta(days=i*7),
                'date_to': datetime.now() + timedelta(days=i*7+1),
            })
            leave.action_approve()
        
        # Get all history
        history = self.env['hr.leave.balance.history'].search([
            ('employee_id', '=', self.employee.id),
        ])
        
        # Check ordering (most recent first)
        dates = history.mapped('date')
        self.assertEqual(dates, sorted(dates, reverse=True))
    
    def test_balance_history_user_tracking(self):
        """Test that user is tracked in balance history"""
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=1),
        })
        leave.action_approve()
        
        history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
        ])
        
        self.assertTrue(history.user_id)
        self.assertEqual(history.user_id, self.env.user)
    
    def test_get_current_balance(self):
        """Test _get_current_balance method"""
        balance_history = self.env['hr.leave.balance.history']
        
        current_balance = balance_history._get_current_balance(
            self.employee.id,
            self.leave_type.id
        )
        
        # Should equal allocation amount
        self.assertEqual(current_balance, 20)
        
        # Create and approve a leave
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        leave.action_approve()
        
        # Balance should be reduced
        new_balance = balance_history._get_current_balance(
            self.employee.id,
            self.leave_type.id
        )
        
        self.assertLess(new_balance, current_balance)
