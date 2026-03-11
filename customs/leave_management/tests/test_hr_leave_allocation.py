# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.tests import TransactionCase, tagged
from datetime import datetime


@tagged('post_install', '-at_install', 'student_leave')
class TestHrLeaveAllocation(TransactionCase):
    
    def setUp(self):
        super(TestHrLeaveAllocation, self).setUp()
        
        self.employee = self.env['hr.employee'].create({
            'name': 'Test Employee',
        })
        
        self.leave_type = self.env['hr.leave.type'].create({
            'name': 'Annual Leave',
            'requires_allocation': 'yes',
        })
    
    def test_create_allocation(self):
        """Test creating an allocation"""
        allocation = self.env['hr.leave.allocation'].create({
            'name': 'Annual Allocation 2024',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'number_of_days': 15,
        })
        
        self.assertEqual(allocation.state, 'draft')
        self.assertEqual(allocation.number_of_days, 15)
    
    def test_allocation_reasons(self):
        """Test different allocation reasons"""
        reasons = ['annual', 'adjustment', 'carry_forward', 'bonus']
        
        for reason in reasons:
            allocation = self.env['hr.leave.allocation'].create({
                'name': f'Allocation {reason}',
                'employee_id': self.employee.id,
                'holiday_status_id': self.leave_type.id,
                'number_of_days': 10,
                'allocation_reason': reason,
            })
            self.assertEqual(allocation.allocation_reason, reason)
    
    def test_allocation_with_notes(self):
        """Test allocation with notes"""
        allocation = self.env['hr.leave.allocation'].create({
            'name': 'Special Allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'number_of_days': 5,
            'notes': 'Bonus allocation for excellent performance',
        })
        
        self.assertEqual(allocation.notes, 'Bonus allocation for excellent performance')
    
    def test_allocation_validation_creates_history(self):
        """Test that validating allocation creates balance history"""
        allocation = self.env['hr.leave.allocation'].create({
            'name': 'Test Allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'number_of_days': 10,
        })
        
        # Validate allocation
        allocation.action_validate()
        
        # Check balance history was created
        history = self.env['hr.leave.balance.history'].search([
            ('employee_id', '=', self.employee.id),
            ('allocation_id', '=', allocation.id),
        ])
        
        self.assertEqual(len(history), 1)
        self.assertEqual(history.change_type, 'allocation')
        self.assertEqual(history.days_changed, 10)
    
    def test_multiple_allocations_same_type(self):
        """Test multiple allocations for same leave type"""
        allocation1 = self.env['hr.leave.allocation'].create({
            'name': 'Allocation 1',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'number_of_days': 10,
            'state': 'validate',
        })
        
        allocation2 = self.env['hr.leave.allocation'].create({
            'name': 'Allocation 2',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'number_of_days': 5,
            'state': 'validate',
        })
        
        # Total should be 15
        allocations = self.env['hr.leave.allocation'].search([
            ('employee_id', '=', self.employee.id),
            ('holiday_status_id', '=', self.leave_type.id),
            ('state', '=', 'validate'),
        ])
        
        total = sum(allocations.mapped('number_of_days'))
        self.assertEqual(total, 15)
