# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
from odoo import fields
import logging

_logger = logging.getLogger(__name__)


class TestCoreFunctionality(TransactionCase):
    """Test cases for core functionality of leave management module"""

    def setUp(self):
        super(TestCoreFunctionality, self).setUp()
        
        # Create test users with different roles
        self.employee_user = self.env['res.users'].create({
            'name': 'Test Employee',
            'login': 'test_employee',
            'email': 'employee@test.com',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])]
        })
        
        self.manager_user = self.env['res.users'].create({
            'name': 'Test Manager',
            'login': 'test_manager',
            'email': 'manager@test.com',
            'groups_id': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('hr_holidays.group_hr_holidays_responsible').id
            ])]
        })
        
        self.hr_user = self.env['res.users'].create({
            'name': 'Test HR User',
            'login': 'test_hr_user',
            'email': 'hruser@test.com',
            'groups_id': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('hr_holidays.group_hr_holidays_user').id
            ])]
        })
        
        self.hr_manager_user = self.env['res.users'].create({
            'name': 'Test HR Manager',
            'login': 'test_hr_manager',
            'email': 'hrmanager@test.com',
            'groups_id': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('hr_holidays.group_hr_holidays_manager').id
            ])]
        })
        
        # Create test employees
        self.employee = self.env['hr.employee'].create({
            'name': 'Test Employee',
            'user_id': self.employee_user.id,
            'work_email': 'employee@test.com'
        })
        
        self.manager_employee = self.env['hr.employee'].create({
            'name': 'Test Manager',
            'user_id': self.manager_user.id,
            'work_email': 'manager@test.com'
        })
        
        # Create test leave types
        self.annual_leave_type = self.env['hr.leave.type'].create({
            'name': 'Test Annual Leave',
            'requires_allocation': 'yes',
            'leave_validation_type': 'both',
            'affects_payroll': True,
            'payroll_percentage': 100.0,
            'max_days_per_request': 15,
            'require_attachment': False
        })
        
        self.sick_leave_type = self.env['hr.leave.type'].create({
            'name': 'Test Sick Leave',
            'requires_allocation': 'yes',
            'leave_validation_type': 'hr',
            'affects_payroll': True,
            'payroll_percentage': 100.0,
            'max_days_per_request': 30,
            'require_attachment': True
        })
        
        self.unpaid_leave_type = self.env['hr.leave.type'].create({
            'name': 'Test Unpaid Leave',
            'requires_allocation': 'no',
            'leave_validation_type': 'both',
            'affects_payroll': True,
            'payroll_percentage': 0.0,
            'max_days_per_request': 0,
            'require_attachment': False
        })

    def test_leave_request_complete_workflow(self):
        """Test complete leave request workflow from draft to approved"""
        # Create allocation first
        allocation = self.env['hr.leave.allocation'].create({
            'name': 'Test Allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.annual_leave_type.id,
            'number_of_days': 20,
            'state': 'validate',
            'allocation_reason': 'annual'
        })
        
        # Employee creates leave request
        leave = self.env['hr.leave'].with_user(self.employee_user).create({
            'name': 'Summer Vacation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.annual_leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5,
            'leave_location': 'Beach Resort'
        })
        
        # Check initial state
        self.assertEqual(leave.state, 'draft', "Leave should start in draft state")
        
        # Employee confirms request
        leave.action_confirm()
        self.assertEqual(leave.state, 'confirm', "Leave should be in confirm state")
        
        # Manager approves (first approval)
        leave.with_user(self.manager_user).action_approve()
        self.assertEqual(leave.state, 'validate1', "Leave should be in validate1 state")
        
        # HR approves (final approval)
        leave.with_user(self.hr_user).action_approve()
        self.assertEqual(leave.state, 'validate', "Leave should be in validate state")
        
        # Check balance history was created
        history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'deduction')
        ])
        self.assertTrue(history, "Balance history should be created")
        self.assertEqual(history.days_changed, -5, "Should deduct 5 days")

    def test_leave_allocation_management(self):
        """Test leave allocation creation and validation"""
        # HR creates allocation
        allocation = self.env['hr.leave.allocation'].with_user(self.hr_user).create({
            'name': 'Annual Allocation 2024',
            'employee_id': self.employee.id,
            'holiday_status_id': self.annual_leave_type.id,
            'number_of_days': 25,
            'allocation_reason': 'annual',
            'notes': 'Standard annual allocation'
        })
        
        # Check initial state
        self.assertEqual(allocation.state, 'draft', "Allocation should start in draft")
        
        # Validate allocation
        allocation.action_validate()
        self.assertEqual(allocation.state, 'validate', "Allocation should be validated")
        
        # Check balance history was created
        history = self.env['hr.leave.balance.history'].search([
            ('allocation_id', '=', allocation.id),
            ('change_type', '=', 'allocation')
        ])
        self.assertTrue(history, "Balance history should be created for allocation")
        self.assertEqual(history.days_changed, 25, "Should add 25 days")
        
        # Check employee can see the allocation
        employee_allocations = self.env['hr.leave.allocation'].with_user(self.employee_user).search([
            ('employee_id', '=', self.employee.id)
        ])
        self.assertIn(allocation, employee_allocations, "Employee should see their allocation")

    def test_balance_history_tracking(self):
        """Test complete balance history functionality"""
        # Create initial allocation
        allocation = self.env['hr.leave.allocation'].create({
            'name': 'Initial Allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.annual_leave_type.id,
            'number_of_days': 20,
            'state': 'validate',
            'allocation_reason': 'annual'
        })
        
        # Create and approve leave
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.annual_leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        leave.action_confirm()
        leave.action_approve()
        
        # Check all history records
        all_history = self.env['hr.leave.balance.history'].search([
            ('employee_id', '=', self.employee.id),
            ('leave_type_id', '=', self.annual_leave_type.id)
        ], order='date, id')
        
        self.assertEqual(len(all_history), 2, "Should have 2 history records")
        
        # Check allocation history
        allocation_history = all_history.filtered(lambda h: h.change_type == 'allocation')
        self.assertEqual(allocation_history.days_changed, 20, "Allocation should add 20 days")
        
        # Check deduction history
        deduction_history = all_history.filtered(lambda h: h.change_type == 'deduction')
        self.assertEqual(deduction_history.days_changed, -5, "Leave should deduct 5 days")
        
        # Check balance progression
        self.assertEqual(allocation_history.balance_after, 20, "After allocation: 20 days")
        self.assertEqual(deduction_history.balance_after, 15, "After leave: 15 days")

    def test_leave_type_extended_features(self):
        """Test extended leave type features"""
        # Test payroll integration
        self.assertTrue(self.annual_leave_type.affects_payroll, "Should affect payroll")
        self.assertEqual(self.annual_leave_type.payroll_percentage, 100.0, "Should be 100% paid")
        
        # Test max days validation
        leave = self.env['hr.leave'].create({
            'name': 'Too Long Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.annual_leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=50),
            'number_of_days': 20  # Exceeds max_days_per_request (15)
        })
        
        # Create allocation first
        self.env['hr.leave.allocation'].create({
            'name': 'Test Allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.annual_leave_type.id,
            'number_of_days': 25,
            'state': 'validate'
        })
        
        # Should fail validation when confirming
        with self.assertRaises(UserError):
            leave.action_confirm()
        
        # Test attachment requirement
        sick_leave = self.env['hr.leave'].create({
            'name': 'Sick Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.sick_leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        
        # Create allocation for sick leave
        self.env['hr.leave.allocation'].create({
            'name': 'Sick Allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.sick_leave_type.id,
            'number_of_days': 10,
            'state': 'validate'
        })
        
        # Should fail without attachment
        with self.assertRaises(UserError):
            sick_leave.action_confirm()

    def test_attachment_management(self):
        """Test attachment functionality and security"""
        # Create leave requiring attachment
        leave = self.env['hr.leave'].create({
            'name': 'Sick Leave with Attachment',
            'employee_id': self.employee.id,
            'holiday_status_id': self.sick_leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        
        # Create allocation
        self.env['hr.leave.allocation'].create({
            'name': 'Sick Allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.sick_leave_type.id,
            'number_of_days': 10,
            'state': 'validate'
        })
        
        # Create valid attachment
        attachment = self.env['ir.attachment'].create({
            'name': 'medical_certificate.pdf',
            'res_model': 'hr.leave',
            'res_id': leave.id,
            'datas': 'dGVzdCBkYXRh'  # base64 encoded 'test data'
        })
        
        # Attach to leave
        leave.write({'attachment_ids': [(6, 0, [attachment.id])]})
        
        # Should now be able to confirm
        leave.action_confirm()
        self.assertEqual(leave.state, 'confirm', "Leave should be confirmed with attachment")

    def test_leave_adjustment_workflow(self):
        """Test leave adjustment by HR Manager"""
        # Create and approve leave
        allocation = self.env['hr.leave.allocation'].create({
            'name': 'Test Allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.annual_leave_type.id,
            'number_of_days': 20,
            'state': 'validate'
        })
        
        leave = self.env['hr.leave'].create({
            'name': 'Leave to Adjust',
            'employee_id': self.employee.id,
            'holiday_status_id': self.annual_leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        leave.action_confirm()
        leave.action_approve()
        
        # HR Manager adjusts leave
        wizard = self.env['hr.leave.adjust.wizard'].with_user(self.hr_manager_user).create({
            'leave_id': leave.id,
            'current_date_from': leave.date_from,
            'current_date_to': leave.date_to,
            'current_days': leave.number_of_days,
            'new_date_from': leave.date_from,
            'new_date_to': leave.date_to + timedelta(days=2),  # Extend by 2 days
            'adjustment_reason': 'Employee requested extension'
        })
        
        # Execute adjustment
        wizard.action_adjust_leave()
        
        # Check leave was updated
        leave.refresh()
        self.assertEqual(leave.number_of_days, 7, "Leave should be extended to 7 days")
        
        # Check adjustment history
        adjustment_history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'adjustment')
        ])
        self.assertTrue(adjustment_history, "Adjustment history should be created")
        self.assertEqual(adjustment_history.days_changed, -2, "Should deduct 2 more days from quota")

    def test_employee_statistics_calculation(self):
        """Test employee leave statistics calculation"""
        # Create allocations
        annual_allocation = self.env['hr.leave.allocation'].create({
            'name': 'Annual 2024',
            'employee_id': self.employee.id,
            'holiday_status_id': self.annual_leave_type.id,
            'number_of_days': 20,
            'state': 'validate'
        })
        
        bonus_allocation = self.env['hr.leave.allocation'].create({
            'name': 'Bonus 2024',
            'employee_id': self.employee.id,
            'holiday_status_id': self.annual_leave_type.id,
            'number_of_days': 5,
            'state': 'validate'
        })
        
        # Take some leave
        leave1 = self.env['hr.leave'].create({
            'name': 'Leave 1',
            'employee_id': self.employee.id,
            'holiday_status_id': self.annual_leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        leave1.action_confirm()
        leave1.action_approve()
        
        leave2 = self.env['hr.leave'].create({
            'name': 'Leave 2',
            'employee_id': self.employee.id,
            'holiday_status_id': self.annual_leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=60),
            'date_to': fields.Datetime.now() + timedelta(days=62),
            'number_of_days': 3
        })
        leave2.action_confirm()
        leave2.action_approve()
        
        # Refresh employee to recalculate statistics
        self.employee.invalidate_cache()
        
        # Check statistics
        # Total allocated: 20 + 5 = 25
        # Total used: 5 + 3 = 8
        # Remaining: 25 - 8 = 17
        self.assertEqual(self.employee.total_leaves_remaining, 17,
                        f"Should have 17 days remaining, got {self.employee.total_leaves_remaining}")

    def test_unpaid_leave_workflow(self):
        """Test unpaid leave workflow (no allocation required)"""
        # Create unpaid leave (no allocation needed)
        unpaid_leave = self.env['hr.leave'].create({
            'name': 'Personal Emergency',
            'employee_id': self.employee.id,
            'holiday_status_id': self.unpaid_leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        
        # Should be able to confirm without allocation
        unpaid_leave.action_confirm()
        self.assertEqual(unpaid_leave.state, 'confirm', "Unpaid leave should be confirmable")
        
        # Approve
        unpaid_leave.action_approve()
        self.assertEqual(unpaid_leave.state, 'validate', "Unpaid leave should be approvable")
        
        # Check no balance history created (no quota impact)
        history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', unpaid_leave.id)
        ])
        self.assertFalse(history, "No balance history should be created for unpaid leave")

    def test_leave_overlap_validation(self):
        """Test leave overlap validation"""
        # Create first leave
        leave1 = self.env['hr.leave'].create({
            'name': 'First Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.unpaid_leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        leave1.action_confirm()
        leave1.action_approve()
        
        # Try to create overlapping leave
        leave2 = self.env['hr.leave'].create({
            'name': 'Overlapping Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.unpaid_leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=32),  # Overlaps with leave1
            'date_to': fields.Datetime.now() + timedelta(days=36),
            'number_of_days': 5
        })
        
        # Should fail validation when confirming
        with self.assertRaises(ValidationError):
            leave2.action_confirm()

    def test_custom_time_fields(self):
        """Test custom time fields storage and validation"""
        # Create leave with custom time
        leave = self.env['hr.leave'].create({
            'name': 'Custom Time Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.unpaid_leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'use_custom_time': True,
            'custom_time_from': 9.5,  # 9:30 AM
            'custom_time_to': 16.0    # 4:00 PM
        })
        
        # Check values are stored
        self.assertTrue(leave.use_custom_time, "Custom time should be enabled")
        self.assertEqual(leave.custom_time_from, 9.5, "Custom time from should be stored")
        self.assertEqual(leave.custom_time_to, 16.0, "Custom time to should be stored")
        
        # Test validation
        with self.assertRaises(ValidationError):
            leave.write({'custom_time_from': 25.0})  # Invalid time
        
        with self.assertRaises(ValidationError):
            leave.write({'custom_time_from': 17.0, 'custom_time_to': 16.0})  # From > To