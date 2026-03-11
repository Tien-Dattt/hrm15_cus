# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.tests import TransactionCase, tagged
from odoo.exceptions import AccessError
from datetime import datetime, timedelta


@tagged('post_install', '-at_install', 'student_leave')
class TestHrLeaveSecurity(TransactionCase):
    
    def setUp(self):
        super(TestHrLeaveSecurity, self).setUp()
        
        # Create users
        self.employee_user1 = self.env['res.users'].create({
            'name': 'Employee 1',
            'login': 'emp1@test.com',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])]
        })
        
        self.employee_user2 = self.env['res.users'].create({
            'name': 'Employee 2',
            'login': 'emp2@test.com',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])]
        })
        
        self.hr_officer = self.env['res.users'].create({
            'name': 'HR Officer',
            'login': 'hr_officer@test.com',
            'groups_id': [(6, 0, [
                self.env.ref('hr_holidays.group_hr_holidays_user').id
            ])]
        })
        
        self.hr_manager = self.env['res.users'].create({
            'name': 'HR Manager',
            'login': 'hr_manager@test.com',
            'groups_id': [(6, 0, [
                self.env.ref('hr_holidays.group_hr_holidays_manager').id
            ])]
        })
        
        # Create employees
        self.employee1 = self.env['hr.employee'].create({
            'name': 'Employee 1',
            'user_id': self.employee_user1.id,
        })
        
        self.employee2 = self.env['hr.employee'].create({
            'name': 'Employee 2',
            'user_id': self.employee_user2.id,
        })
        
        # Create leave type
        self.leave_type = self.env['hr.leave.type'].create({
            'name': 'Annual Leave',
            'requires_allocation': 'yes',
        })
        
        # Create allocations
        for employee in [self.employee1, self.employee2]:
            self.env['hr.leave.allocation'].create({
                'name': 'Allocation',
                'employee_id': employee.id,
                'holiday_status_id': self.leave_type.id,
                'number_of_days': 10,
                'state': 'validate',
            })
    
    def test_employee_can_create_own_leave(self):
        """Test employee can create their own leave"""
        leave = self.env['hr.leave'].sudo(self.employee_user1).create({
            'name': 'My Leave',
            'employee_id': self.employee1.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        
        self.assertTrue(leave.id)
    
    def test_employee_can_read_own_leave(self):
        """Test employee can read their own leave"""
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee1.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        
        # Employee should be able to read
        leave_read = self.env['hr.leave'].sudo(self.employee_user1).browse(leave.id)
        self.assertEqual(leave_read.name, 'Test Leave')
    
    def test_employee_cannot_read_others_leave(self):
        """Test employee cannot read other employee's leave"""
        leave = self.env['hr.leave'].create({
            'name': 'Other Leave',
            'employee_id': self.employee2.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        
        # Employee 1 should not see Employee 2's leave
        leaves = self.env['hr.leave'].sudo(self.employee_user1).search([
            ('id', '=', leave.id)
        ])
        
        self.assertEqual(len(leaves), 0)
    
    def test_hr_officer_can_read_all_leaves(self):
        """Test HR Officer can read all leaves"""
        leave1 = self.env['hr.leave'].create({
            'name': 'Leave 1',
            'employee_id': self.employee1.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        
        leave2 = self.env['hr.leave'].create({
            'name': 'Leave 2',
            'employee_id': self.employee2.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        
        # HR Officer should see both
        leaves = self.env['hr.leave'].sudo(self.hr_officer).search([
            ('id', 'in', [leave1.id, leave2.id])
        ])
        
        self.assertEqual(len(leaves), 2)
    
    def test_hr_manager_can_adjust_leave(self):
        """Test HR Manager can adjust approved leave"""
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee1.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        leave.action_confirm()
        leave.action_approve()
        
        # HR Manager should be able to open adjust wizard
        result = leave.sudo(self.hr_manager).action_adjust_leave()
        self.assertEqual(result['type'], 'ir.actions.act_window')
    
    def test_employee_cannot_adjust_leave(self):
        """Test employee cannot adjust approved leave"""
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee1.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        leave.action_confirm()
        leave.action_approve()
        
        # Employee should not be able to adjust
        from odoo.exceptions import UserError
        with self.assertRaises(UserError):
            leave.sudo(self.employee_user1).action_adjust_leave()
    
    def test_balance_history_access(self):
        """Test balance history access rights"""
        # Create leave to generate history
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee1.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        leave.action_approve()
        
        # Employee should see own history
        history = self.env['hr.leave.balance.history'].sudo(self.employee_user1).search([
            ('employee_id', '=', self.employee1.id)
        ])
        self.assertGreater(len(history), 0)
        
        # Employee should not see other's history
        history_other = self.env['hr.leave.balance.history'].sudo(self.employee_user1).search([
            ('employee_id', '=', self.employee2.id)
        ])
        self.assertEqual(len(history_other), 0)
        
        # HR should see all history
        history_all = self.env['hr.leave.balance.history'].sudo(self.hr_officer).search([])
        self.assertGreater(len(history_all), 0)
    
    def test_leave_type_access(self):
        """Test leave type access rights"""
        # All users should be able to read leave types
        leave_types = self.env['hr.leave.type'].sudo(self.employee_user1).search([])
        self.assertGreater(len(leave_types), 0)
        
        # Only HR Manager should create leave types
        # This is controlled by model access rights
        pass  # Tested via ir.model.access.csv
