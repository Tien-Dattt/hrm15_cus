# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.tests import TransactionCase, tagged
from datetime import datetime, timedelta


@tagged('post_install', '-at_install', 'student_leave')
class TestHrLeaveWorkflow(TransactionCase):
    
    def setUp(self):
        super(TestHrLeaveWorkflow, self).setUp()
        
        # Create users with different roles
        self.employee_user = self.env['res.users'].create({
            'name': 'Employee User',
            'login': 'employee@test.com',
            'email': 'employee@test.com',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])]
        })
        
        self.manager_user = self.env['res.users'].create({
            'name': 'Manager User',
            'login': 'manager@test.com',
            'email': 'manager@test.com',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])]
        })
        
        self.hr_user = self.env['res.users'].create({
            'name': 'HR User',
            'login': 'hr@test.com',
            'email': 'hr@test.com',
            'groups_id': [(6, 0, [
                self.env.ref('hr_holidays.group_hr_holidays_manager').id
            ])]
        })
        
        # Create employees
        self.employee = self.env['hr.employee'].create({
            'name': 'Test Employee',
            'user_id': self.employee_user.id,
        })
        
        self.manager_employee = self.env['hr.employee'].create({
            'name': 'Test Manager',
            'user_id': self.manager_user.id,
        })
        
        # Set manager relationship
        self.employee.parent_id = self.manager_employee
        
        # Create leave type
        self.leave_type_single = self.env['hr.leave.type'].create({
            'name': 'Single Validation Leave',
            'requires_allocation': 'yes',
            'leave_validation_type': 'hr',
        })
        
        self.leave_type_double = self.env['hr.leave.type'].create({
            'name': 'Double Validation Leave',
            'requires_allocation': 'yes',
            'leave_validation_type': 'both',
        })
        
        # Create allocations
        for leave_type in [self.leave_type_single, self.leave_type_double]:
            self.env['hr.leave.allocation'].create({
                'name': f'Allocation {leave_type.name}',
                'employee_id': self.employee.id,
                'holiday_status_id': leave_type.id,
                'number_of_days': 10,
                'state': 'validate',
            })
    
    def test_single_approval_workflow(self):
        """Test complete single approval workflow"""
        # Employee creates leave
        leave = self.env['hr.leave'].sudo(self.employee_user).create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_single.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        
        self.assertEqual(leave.state, 'draft')
        
        # Employee confirms leave
        leave.action_confirm()
        self.assertEqual(leave.state, 'confirm')
        
        # HR approves leave
        leave.sudo(self.hr_user).action_approve()
        self.assertEqual(leave.state, 'validate')
    
    def test_double_approval_workflow(self):
        """Test complete double approval workflow"""
        # Employee creates and confirms leave
        leave = self.env['hr.leave'].sudo(self.employee_user).create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_double.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        leave.action_confirm()
        
        # Manager approves (first approval)
        leave.sudo(self.manager_user).action_approve()
        self.assertEqual(leave.state, 'validate1')
        
        # HR approves (final approval)
        leave.sudo(self.hr_user).action_validate()
        self.assertEqual(leave.state, 'validate')
    
    def test_leave_refusal_workflow(self):
        """Test leave refusal workflow"""
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_single.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        leave.action_confirm()
        
        # HR refuses leave
        leave.sudo(self.hr_user).action_refuse()
        self.assertEqual(leave.state, 'refuse')
    
    def test_leave_cancellation(self):
        """Test leave cancellation"""
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_single.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        leave.action_confirm()
        
        # Cancel leave
        leave.action_draft()
        self.assertEqual(leave.state, 'draft')
    
    def test_approved_leave_creates_calendar_event(self):
        """Test that approved leave creates calendar event"""
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_single.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        leave.action_confirm()
        leave.action_approve()
        
        # Check calendar event exists
        calendar_leaves = self.env['resource.calendar.leaves'].search([
            ('resource_id', '=', self.employee.resource_id.id),
        ])
        
        self.assertGreater(len(calendar_leaves), 0)
    
    def test_workflow_state_transitions(self):
        """Test all possible state transitions"""
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_single.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        
        # draft → confirm
        self.assertEqual(leave.state, 'draft')
        leave.action_confirm()
        self.assertEqual(leave.state, 'confirm')
        
        # confirm → validate
        leave.action_approve()
        self.assertEqual(leave.state, 'validate')
    
    def test_balance_updated_after_approval(self):
        """Test that balance is updated after approval"""
        # Get initial balance
        initial_balance = self.env['hr.leave.balance.history']._get_current_balance(
            self.employee.id,
            self.leave_type_single.id
        )
        
        # Create and approve leave
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_single.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        leave.action_confirm()
        leave.action_approve()
        
        # Get new balance
        new_balance = self.env['hr.leave.balance.history']._get_current_balance(
            self.employee.id,
            self.leave_type_single.id
        )
        
        # Balance should be reduced
        self.assertLess(new_balance, initial_balance)
        self.assertAlmostEqual(
            new_balance,
            initial_balance - leave.number_of_days,
            places=2
        )
