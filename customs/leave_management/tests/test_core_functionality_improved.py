# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
from odoo import fields
import logging

_logger = logging.getLogger(__name__)


class TestCoreFunctionalityImproved(TransactionCase):
    """
    Improved core functionality tests based on senior developer feedback
    
    Purpose: Test main business logic with proper Odoo patterns
    Expected: These tests should always PASS
    """

    def setUp(self):
        super(TestCoreFunctionalityImproved, self).setUp()
        
        # Create test users with proper groups
        self.employee_user = self.env['res.users'].create({
            'name': 'Test Employee Core',
            'login': 'test_employee_core',
            'email': 'employee.core@test.com',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])]
        })
        
        self.manager_user = self.env['res.users'].create({
            'name': 'Test Manager Core',
            'login': 'test_manager_core',
            'email': 'manager.core@test.com',
            'groups_id': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('hr_holidays.group_hr_holidays_responsible').id
            ])]
        })
        
        self.hr_user = self.env['res.users'].create({
            'name': 'Test HR User Core',
            'login': 'test_hr_user_core',
            'email': 'hruser.core@test.com',
            'groups_id': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('hr_holidays.group_hr_holidays_user').id
            ])]
        })
        
        self.hr_manager_user = self.env['res.users'].create({
            'name': 'Test HR Manager Core',
            'login': 'test_hr_manager_core',
            'email': 'hrmanager.core@test.com',
            'groups_id': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('hr_holidays.group_hr_holidays_manager').id
            ])]
        })
        
        # Create test employees
        self.employee = self.env['hr.employee'].create({
            'name': 'Test Employee Core',
            'user_id': self.employee_user.id,
            'work_email': 'employee.core@test.com'
        })
        
        # Create test leave types with different validation flows
        self.leave_type_hr_only = self.env['hr.leave.type'].create({
            'name': 'Test HR Only Leave',
            'requires_allocation': 'yes',
            'leave_validation_type': 'hr',  # Single approval
            'affects_payroll': True,
            'payroll_percentage': 100.0,
            'max_days_per_request': 15,
            'require_attachment': False
        })
        
        self.leave_type_both = self.env['hr.leave.type'].create({
            'name': 'Test Both Approval Leave',
            'requires_allocation': 'yes',
            'leave_validation_type': 'both',  # Double approval
            'affects_payroll': True,
            'payroll_percentage': 75.0,
            'max_days_per_request': 10,
            'require_attachment': True
        })
        
        self.leave_type_unpaid = self.env['hr.leave.type'].create({
            'name': 'Test Unpaid Leave',
            'requires_allocation': 'no',
            'leave_validation_type': 'hr',
            'affects_payroll': True,
            'payroll_percentage': 0.0,
            'max_days_per_request': 0,
            'require_attachment': False
        })

    def create_allocation_with_workflow(self, employee, leave_type, days):
        """Create allocation using proper workflow"""
        allocation = self.env['hr.leave.allocation'].create({
            'name': f'Test Allocation - {employee.name}',
            'employee_id': employee.id,
            'holiday_status_id': leave_type.id,
            'number_of_days': days,
            'allocation_reason': 'annual'
        })
        allocation.action_validate()
        return allocation
    def test_core_001a_single_approval_workflow(self):
        """
        CORE-001A: Test HR-only approval flow
        
        Expected: Single-step approval workflow ✅
        """
        # Setup
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_hr_only, 20
        )
        
        # Employee creates leave
        leave = self.env['hr.leave'].with_user(self.employee_user).create({
            'name': 'Test Single Approval',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_hr_only.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        
        # Check initial state
        self.assertEqual(leave.state, 'draft', "Leave should start in draft state")
        
        # Employee confirms
        leave.action_confirm()
        self.assertEqual(leave.state, 'confirm', "Leave should be in confirm state")
        
        # HR approves directly (single approval)
        leave.with_user(self.hr_user).action_approve()
        self.assertEqual(leave.state, 'validate', "Leave should go directly to validate state")
        
        # Check balance history created
        history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'deduction')
        ])
        self.assertTrue(history, "Balance history should be created")
        self.assertEqual(history.days_changed, -5, "Should deduct 5 days")

    def test_core_001b_double_approval_workflow(self):
        """
        CORE-001B: Test Manager + HR approval flow
        
        Expected: Two-step approval workflow ✅
        """
        # Setup
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_both, 20
        )
        
        # Employee creates leave
        leave = self.env['hr.leave'].with_user(self.employee_user).create({
            'name': 'Test Double Approval',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_both.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        
        # Employee confirms
        leave.action_confirm()
        self.assertEqual(leave.state, 'confirm', "Leave should be in confirm state")
        
        # Manager approves (first approval)
        leave.with_user(self.manager_user).action_approve()
        self.assertEqual(leave.state, 'validate1', "Leave should be in validate1 state")
        
        # Check no deduction history yet
        history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'deduction')
        ])
        self.assertFalse(history, "No deduction history should exist after first approval")
        
        # HR approves (final approval)
        leave.with_user(self.hr_user).action_approve()
        self.assertEqual(leave.state, 'validate', "Leave should be in validate state")
        
        # Check deduction history created at final approval
        history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'deduction')
        ])
        self.assertTrue(history, "Balance history should be created at final approval")
        self.assertEqual(history.days_changed, -5, "Should deduct 5 days")

    def test_core_002_leave_allocation_management(self):
        """
        CORE-002: Test allocation creation and validation
        
        Expected: Proper allocation workflow with history ✅
        """
        # HR creates allocation (draft state)
        allocation = self.env['hr.leave.allocation'].with_user(self.hr_user).create({
            'name': 'Test Allocation Management',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_hr_only.id,
            'number_of_days': 25,
            'allocation_reason': 'annual',
            'notes': 'Annual allocation for testing'
        })
        
        # Check initial state
        self.assertEqual(allocation.state, 'draft', "Allocation should start in draft")
        
        # Validate allocation using proper workflow
        allocation.action_validate()
        self.assertEqual(allocation.state, 'validate', "Allocation should be validated")
        
        # Check balance history was created
        history = self.env['hr.leave.balance.history'].search([
            ('allocation_id', '=', allocation.id),
            ('change_type', '=', 'allocation')
        ])
        self.assertTrue(history, "Balance history should be created for allocation")
        self.assertEqual(history.days_changed, 25, "Should add 25 days")
        self.assertEqual(history.balance_after, 25, "Balance after should be 25")
        
        # Check employee can see the allocation
        employee_allocations = self.env['hr.leave.allocation'].with_user(self.employee_user).search([
            ('employee_id', '=', self.employee.id)
        ])
        self.assertIn(allocation, employee_allocations, "Employee should see their allocation")

    def test_core_003_balance_history_tracking(self):
        """
        CORE-003: Test complete balance history audit trail
        
        Expected: Complete audit trail with accurate balances ✅
        """
        # Create initial allocation
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_hr_only, 20
        )
        
        # Create and approve first leave
        leave1 = self.env['hr.leave'].create({
            'name': 'Test Leave 1',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_hr_only.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        leave1.action_confirm()
        leave1.action_approve()
        
        # Adjust the leave (add 2 more days)
        wizard = self.env['hr.leave.adjust.wizard'].with_user(self.hr_manager_user).create({
            'leave_id': leave1.id,
            'current_date_from': leave1.date_from,
            'current_date_to': leave1.date_to,
            'current_days': leave1.number_of_days,
            'new_date_from': leave1.date_from,
            'new_date_to': leave1.date_to + timedelta(days=2),
            'adjustment_reason': 'Extended leave'
        })
        wizard.action_adjust_leave()
        
        # Create, approve, then refuse another leave
        leave2 = self.env['hr.leave'].create({
            'name': 'Test Leave 2',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_hr_only.id,
            'date_from': fields.Datetime.now() + timedelta(days=60),
            'date_to': fields.Datetime.now() + timedelta(days=62),
            'number_of_days': 3
        })
        leave2.action_confirm()
        leave2.action_approve()
        leave2.action_refuse()  # This should restore quota
        
        # Check all history records in chronological order
        all_history = self.env['hr.leave.balance.history'].search([
            ('employee_id', '=', self.employee.id),
            ('leave_type_id', '=', self.leave_type_hr_only.id)
        ], order='date, id')
        
        # Should have: allocation, deduction1, adjustment, deduction2, restoration
        self.assertEqual(len(all_history), 5, "Should have 5 history records")
        
        # Verify balance progression
        expected_balances = [20, 15, 13, 10, 13]  # allocation, -5, -2, -3, +3
        for i, history in enumerate(all_history):
            self.assertEqual(history.balance_after, expected_balances[i],
                           f"History record {i+1} should have balance_after = {expected_balances[i]}")

    def test_core_004_leave_type_extended_features(self):
        """
        CORE-004: Test payroll integration and limits
        
        Expected: All extended features working ✅
        """
        # Test payroll integration
        self.assertTrue(self.leave_type_both.affects_payroll, "Should affect payroll")
        self.assertEqual(self.leave_type_both.payroll_percentage, 75.0, "Should be 75% paid")
        
        # Test max days validation
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_both, 25
        )
        
        leave = self.env['hr.leave'].create({
            'name': 'Too Long Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_both.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=44),  # 15 days
            'number_of_days': 15  # Exceeds max_days_per_request (10)
        })
        
        # Should fail validation when confirming
        with self.assertRaises(UserError):
            leave.action_confirm()
        
        # Test attachment requirement
        leave_with_attachment = self.env['hr.leave'].create({
            'name': 'Leave Requiring Attachment',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_both.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        
        # Should fail without attachment
        with self.assertRaises(UserError):
            leave_with_attachment.action_confirm()

    def test_core_005a_attachment_requirement(self):
        """
        CORE-005A: Test attachment requirement validation
        
        Expected: Attachment requirement enforced ✅
        """
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_both, 20
        )
        
        leave = self.env['hr.leave'].create({
            'name': 'Leave Requiring Attachment',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_both.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        
        # Should fail without attachment
        with self.assertRaises(UserError):
            leave.action_confirm()
        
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

    def test_core_006_leave_overlap_validation(self):
        """
        CORE-006: Test leave overlap prevention
        
        Expected: Overlap validation prevents conflicting leaves ✅
        """
        # Create first leave
        leave1 = self.env['hr.leave'].create({
            'name': 'First Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_unpaid.id,  # No allocation needed
            'date_from': datetime(2025, 1, 1, 8, 0, 0),
            'date_to': datetime(2025, 1, 5, 18, 0, 0),
            'number_of_days': 5
        })
        leave1.action_confirm()
        leave1.action_approve()
        
        # Try to create overlapping leave
        leave2 = self.env['hr.leave'].create({
            'name': 'Overlapping Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_unpaid.id,
            'date_from': datetime(2025, 1, 3, 8, 0, 0),  # Overlaps with leave1
            'date_to': datetime(2025, 1, 7, 18, 0, 0),
            'number_of_days': 5
        })
        
        # Should fail validation when confirming
        with self.assertRaises(ValidationError):
            leave2.action_confirm()

    def test_core_007_max_days_validation(self):
        """
        CORE-007: Test max days limit enforcement
        
        Expected: Max days validation enforced ✅
        """
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_both, 25  # max_days_per_request = 10
        )
        
        # Try to create leave exceeding max days
        leave = self.env['hr.leave'].create({
            'name': 'Too Long Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_both.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=44),  # 15 days
            'number_of_days': 15  # Exceeds max_days_per_request (10)
        })
        
        # Should fail validation when confirming
        with self.assertRaises(UserError):
            leave.action_confirm()
        
        # Valid leave within limit should work
        valid_leave = self.env['hr.leave'].create({
            'name': 'Valid Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_both.id,
            'date_from': fields.Datetime.now() + timedelta(days=60),
            'date_to': fields.Datetime.now() + timedelta(days=67),  # 8 days
            'number_of_days': 8  # Within limit
        })
        
        # Create attachment (required for this leave type)
        attachment = self.env['ir.attachment'].create({
            'name': 'valid_certificate.pdf',
            'res_model': 'hr.leave',
            'res_id': valid_leave.id,
            'datas': 'dGVzdA=='
        })
        valid_leave.write({'attachment_ids': [(6, 0, [attachment.id])]})
        
        # Should confirm successfully
        valid_leave.action_confirm()
        self.assertEqual(valid_leave.state, 'confirm', "Valid leave should be confirmed")

    def test_core_008_payroll_percentage_constraint(self):
        """
        CORE-008: Test payroll percentage validation
        
        Expected: Percentage must be 0-100 ✅
        """
        # Test invalid negative percentage
        with self.assertRaises(ValidationError):
            self.env['hr.leave.type'].create({
                'name': 'Invalid Negative Percentage',
                'payroll_percentage': -10.0
            })
        
        # Test invalid percentage over 100
        with self.assertRaises(ValidationError):
            self.env['hr.leave.type'].create({
                'name': 'Invalid High Percentage',
                'payroll_percentage': 120.0
            })
        
        # Test valid percentages
        valid_leave_type = self.env['hr.leave.type'].create({
            'name': 'Valid Percentage',
            'payroll_percentage': 50.0
        })
        self.assertEqual(valid_leave_type.payroll_percentage, 50.0, "Valid percentage should be accepted")

    def test_core_009_unpaid_leave_workflow(self):
        """
        CORE-009: Test leaves without allocation requirement
        
        Expected: Unpaid leaves work without allocations ✅
        """
        # Create unpaid leave (no allocation needed)
        unpaid_leave = self.env['hr.leave'].create({
            'name': 'Personal Emergency',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_unpaid.id,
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

    def test_core_010_employee_statistics_calculation(self):
        """
        CORE-010: Test employee leave statistics
        
        Expected: Accurate statistics with optimized queries ✅
        """
        # Create allocations
        annual_allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_hr_only, 20
        )
        bonus_allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_hr_only, 5
        )
        
        # Take some leave
        leave1 = self.env['hr.leave'].create({
            'name': 'Leave 1',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_hr_only.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        leave1.action_confirm()
        leave1.action_approve()
        
        leave2 = self.env['hr.leave'].create({
            'name': 'Leave 2',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_hr_only.id,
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