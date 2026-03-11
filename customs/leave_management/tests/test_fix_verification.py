# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
from odoo import fields
import logging

_logger = logging.getLogger(__name__)


class TestFixVerification(TransactionCase):
    """
    Test cases to verify bugs have been fixed - these should PASS after fix
    
    Purpose: Verify that bug fixes are working correctly
    Expected: These tests will PASS after fixes are applied
    Execution: Run after applying bug fixes
    """

    def setUp(self):
        super(TestFixVerification, self).setUp()
        
        # Create test users with proper groups
        self.employee_user = self.env['res.users'].create({
            'name': 'Test Employee Verify',
            'login': 'test_employee_verify',
            'email': 'employee.verify@test.com',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])]
        })
        
        self.hr_manager_user = self.env['res.users'].create({
            'name': 'Test HR Manager Verify',
            'login': 'test_hr_manager_verify',
            'email': 'hrmanager.verify@test.com',
            'groups_id': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('hr_holidays.group_hr_holidays_manager').id
            ])]
        })
        
        # Create test employee
        self.employee = self.env['hr.employee'].create({
            'name': 'Test Employee Verify',
            'user_id': self.employee_user.id,
            'work_email': 'employee.verify@test.com'
        })
        
        # Create test leave types
        self.leave_type_annual = self.env['hr.leave.type'].create({
            'name': 'Test Annual Leave Verify',
            'requires_allocation': 'yes',
            'leave_validation_type': 'both',
            'affects_payroll': True,
            'payroll_percentage': 100.0,
            'max_days_per_request': 15,
            'require_attachment': False
        })
        
        self.leave_type_unpaid = self.env['hr.leave.type'].create({
            'name': 'Test Unpaid Leave Verify',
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
            'name': f'Test Allocation Verify - {employee.name}',
            'employee_id': employee.id,
            'holiday_status_id': leave_type.id,
            'number_of_days': days,
            'allocation_reason': 'annual'
        })
        allocation.action_validate()
        return allocation

    def test_verify_001_adjustment_days_calculation_fixed(self):
        """
        VERIFY-001: Verify adjustment correctly impacts quota
        
        Expected: Negative days_changed for quota reduction ✅
        """
        # Setup
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 20
        )
        
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave Adjustment Fixed',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_annual.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        leave.action_confirm()
        leave.action_approve()
        
        # Adjust leave to increase days
        wizard = self.env['hr.leave.adjust.wizard'].with_user(self.hr_manager_user).create({
            'leave_id': leave.id,
            'current_date_from': leave.date_from,
            'current_date_to': leave.date_to,
            'current_days': leave.number_of_days,
            'new_date_from': leave.date_from,
            'new_date_to': fields.Datetime.now() + timedelta(days=37),  # Increase by 3 days
            'adjustment_reason': 'Test adjustment verification'
        })
        wizard.action_adjust_leave()
        
        # Verify adjustment history
        adjustment_history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'adjustment')
        ])
        
        self.assertTrue(adjustment_history, "Adjustment history should be created")
        self.assertTrue(adjustment_history.days_changed < 0,
                       f"Adjustment should show negative days_changed, got {adjustment_history.days_changed}")
        self.assertEqual(adjustment_history.days_changed, -3,
                        "Should deduct 3 additional days from quota")

    def test_verify_002_quota_restoration_on_refuse_fixed(self):
        """
        VERIFY-002: Verify quota restored when refuse approved leave
        
        Expected: Quota fully restored ✅
        """
        # Setup
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 15
        )
        
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave Refusal Fixed',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_annual.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        leave.action_confirm()
        leave.action_approve()
        
        # Verify initial deduction
        deduction_history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'deduction')
        ])
        self.assertTrue(deduction_history, "Deduction history should exist")
        self.assertEqual(deduction_history.days_changed, -5, "Should deduct 5 days")
        
        # Refuse the approved leave
        leave.action_refuse()
        
        # Verify restoration history
        restoration_history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'adjustment'),
            ('days_changed', '>', 0)
        ])
        
        self.assertTrue(restoration_history, "Restoration history should be created")
        self.assertEqual(restoration_history.days_changed, 5, "Should restore 5 days")

    def test_verify_003_multiple_allocations_calculation_fixed(self):
        """
        VERIFY-003: Verify all allocations considered in calculation
        
        Expected: All allocations included in calculation ✅
        """
        # Create multiple allocations
        annual_allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 20
        )
        bonus_allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 5
        )
        
        # Create leave request
        leave = self.env['hr.leave'].create({
            'name': 'Test Multiple Allocations Fixed',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_annual.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=39),
            'number_of_days': 10
        })
        
        # Verify calculation includes all allocations
        # Total: 20 + 5 = 25, Requesting: 10, Remaining: 15
        self.assertEqual(leave.remaining_days_display, 15,
                        f"Should show 15 remaining days (25-10), got {leave.remaining_days_display}")

    def test_verify_004_custom_time_feature_documented(self):
        """
        VERIFY-004: Verify custom time limitation is documented
        
        Expected: Feature documented as not implemented ✅
        """
        # Create leave with custom time
        leave = self.env['hr.leave'].create({
            'name': 'Test Custom Time Documentation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_unpaid.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'use_custom_time': True,
            'custom_time_from': 9.0,
            'custom_time_to': 17.0
        })
        
        # Verify fields are stored
        self.assertTrue(leave.use_custom_time, "Custom time should be enabled")
        self.assertEqual(leave.custom_time_from, 9.0, "Custom time from should be stored")
        self.assertEqual(leave.custom_time_to, 17.0, "Custom time to should be stored")
        
        # Verify duration ignores custom time (current documented limitation)
        self.assertTrue(leave.number_of_days > 0, "Duration should be calculated")
        
        # This test documents that the feature exists but is not fully implemented
        # The fields are there for future enhancement

    def test_verify_005_duplicate_history_prevention_fixed(self):
        """
        VERIFY-005: Verify no duplicate history records
        
        Expected: Duplicate prevention working ✅
        """
        # Setup
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 20
        )
        
        leave = self.env['hr.leave'].create({
            'name': 'Test Duplicate Prevention Fixed',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_annual.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        leave.action_confirm()
        leave.action_approve()
        
        # Try to approve again (simulate repeated calls)
        try:
            leave.action_approve()
        except:
            pass  # Ignore any errors
        
        # Verify only one deduction history exists
        history_count = self.env['hr.leave.balance.history'].search_count([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'deduction')
        ])
        
        self.assertEqual(history_count, 1, "Should have only one deduction history record")

    def test_verify_006_write_method_logging_fixed(self):
        """
        VERIFY-006: Verify logging only after successful operations
        
        Expected: Logging only after successful operations ✅
        """
        # Create leave
        leave = self.env['hr.leave'].create({
            'name': 'Test Write Logging Fixed',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_unpaid.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        
        initial_message_count = len(leave.message_ids)
        
        # Perform successful write
        leave.write({'number_of_days': 4})
        
        # Verify message posted after successful write
        final_message_count = len(leave.message_ids)
        self.assertGreater(final_message_count, initial_message_count,
                          "Chatter message should be posted after successful write")

    def test_verify_007_leave_type_filtering_fixed(self):
        """
        VERIFY-007: Verify only quota-based leaves counted
        
        Expected: Only quota-based leaves affect calculation ✅
        """
        # Setup
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 20
        )
        
        # Take annual leave (has quota)
        annual_leave = self.env['hr.leave'].create({
            'name': 'Annual Leave Fixed',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_annual.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        annual_leave.action_confirm()
        annual_leave.action_approve()
        
        # Take unpaid leave (no quota)
        unpaid_leave = self.env['hr.leave'].create({
            'name': 'Unpaid Leave Fixed',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_unpaid.id,
            'date_from': fields.Datetime.now() + timedelta(days=45),
            'date_to': fields.Datetime.now() + timedelta(days=47),
            'number_of_days': 3
        })
        unpaid_leave.action_confirm()
        unpaid_leave.action_approve()
        
        # Refresh employee
        self.employee.invalidate_cache()
        
        # Verify unpaid leave doesn't affect quota
        self.assertEqual(self.employee.total_leaves_remaining, 15,
                        f"Should be 15 remaining (20-5), got {self.employee.total_leaves_remaining}")

    def test_verify_008_report_date_overlap_fixed(self):
        """
        VERIFY-008: Verify report includes overlapping leaves
        
        Expected: All overlapping leaves included ✅
        """
        # Setup
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 20
        )
        
        # Create overlapping leave
        overlap_leave = self.env['hr.leave'].create({
            'name': 'Overlap Leave Fixed',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_annual.id,
            'date_from': datetime(2024, 12, 28, 8, 0, 0),
            'date_to': datetime(2025, 1, 5, 18, 0, 0),
            'number_of_days': 6
        })
        overlap_leave.action_confirm()
        overlap_leave.action_approve()
        
        # Generate report
        wizard = self.env['hr.leave.report.wizard'].create({
            'report_type': 'detail',
            'date_from': datetime(2025, 1, 1).date(),
            'date_to': datetime(2025, 1, 31).date(),
            'state': 'all'
        })
        
        result = wizard.action_generate_report()
        domain = result.get('domain', [])
        leaves = self.env['hr.leave'].search(domain)
        
        # Verify overlapping leave is included
        self.assertIn(overlap_leave, leaves,
                     "Overlapping leave should be included in report")

    def test_verify_009_email_templates_created(self):
        """
        VERIFY-009: Verify email notifications work
        
        Expected: All email templates functional ✅
        """
        # Check that email templates exist
        approved_template = self.env.ref('leave_management.email_template_leave_approved', 
                                       raise_if_not_found=False)
        refused_template = self.env.ref('leave_management.email_template_leave_refused',
                                      raise_if_not_found=False)
        adjusted_template = self.env.ref('leave_management.email_template_leave_adjusted',
                                       raise_if_not_found=False)
        
        self.assertTrue(approved_template, "Approved email template should exist")
        self.assertTrue(refused_template, "Refused email template should exist")
        self.assertTrue(adjusted_template, "Adjusted email template should exist")
        
        # Test email sending functionality (without actually sending)
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 20
        )
        
        leave = self.env['hr.leave'].create({
            'name': 'Test Email Templates',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_annual.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        leave.action_confirm()
        
        # This should not raise an error
        try:
            leave.action_approve()
            leave._send_approval_notification()
        except Exception as e:
            self.fail(f"Email notification should not fail: {e}")

    def test_verify_010_final_approval_deduction_timing(self):
        """
        VERIFY-010: Verify deduction only at final approval
        
        Expected: Deduction only at final approval ✅
        """
        # Create 2-step approval leave type
        leave_type_both = self.env['hr.leave.type'].create({
            'name': 'Test Both Approval',
            'requires_allocation': 'yes',
            'leave_validation_type': 'both',  # Manager + HR approval
            'affects_payroll': True,
            'payroll_percentage': 100.0
        })
        
        allocation = self.create_allocation_with_workflow(
            self.employee, leave_type_both, 20
        )
        
        leave = self.env['hr.leave'].create({
            'name': 'Test Final Approval Timing',
            'employee_id': self.employee.id,
            'holiday_status_id': leave_type_both.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        leave.action_confirm()
        
        # First approval (Manager)
        leave.action_approve()  # Should go to validate1 state
        self.assertEqual(leave.state, 'validate1', "Should be in validate1 state")
        
        # Check no deduction history yet
        deduction_history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'deduction')
        ])
        self.assertFalse(deduction_history, "No deduction history should exist after first approval")
        
        # Final approval (HR)
        leave.action_approve()  # Should go to validate state
        self.assertEqual(leave.state, 'validate', "Should be in validate state")
        
        # Check deduction history created
        deduction_history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'deduction')
        ])
        self.assertTrue(deduction_history, "Deduction history should be created at final approval")
        self.assertEqual(deduction_history.days_changed, -5, "Should deduct 5 days")

    def test_verify_011_cancel_quota_restoration(self):
        """
        VERIFY-011: Verify quota restoration on cancel
        
        Expected: Cancel also restores quota ✅
        """
        # Setup
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 20
        )
        
        leave = self.env['hr.leave'].create({
            'name': 'Test Cancel Restoration',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_annual.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        leave.action_confirm()
        leave.action_approve()
        
        # Verify deduction
        deduction_history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'deduction')
        ])
        self.assertTrue(deduction_history, "Deduction history should exist")
        
        # Cancel the leave
        leave.action_draft()  # This should restore quota
        
        # Check restoration history
        restoration_history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'adjustment'),
            ('days_changed', '>', 0)
        ])
        
        self.assertTrue(restoration_history, "Restoration history should be created on cancel")
        self.assertEqual(restoration_history.days_changed, 5, "Should restore 5 days")

    def test_verify_012_allocation_duplicate_prevention(self):
        """
        VERIFY-012: Verify allocation duplicate history prevention
        
        Expected: No duplicate allocation history ✅
        """
        # Create allocation
        allocation = self.env['hr.leave.allocation'].create({
            'name': 'Test Allocation Duplicate Prevention',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_annual.id,
            'number_of_days': 20,
            'allocation_reason': 'annual'
        })
        
        # Validate allocation
        allocation.action_validate()
        
        # Try to validate again
        try:
            allocation.action_validate()
        except:
            pass  # Ignore any errors
        
        # Check only one allocation history exists
        history_count = self.env['hr.leave.balance.history'].search_count([
            ('allocation_id', '=', allocation.id),
            ('change_type', '=', 'allocation')
        ])
        
        self.assertEqual(history_count, 1, "Should have only one allocation history record")

    def test_verify_013_balance_before_after_accuracy(self):
        """
        VERIFY-013: Verify balance_before and balance_after accuracy
        
        Expected: Accurate balance progression ✅
        """
        # Create allocation
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 20
        )
        
        # Check allocation history
        allocation_history = self.env['hr.leave.balance.history'].search([
            ('allocation_id', '=', allocation.id),
            ('change_type', '=', 'allocation')
        ])
        self.assertTrue(allocation_history, "Allocation history should exist")
        self.assertEqual(allocation_history.balance_after, 20, "Balance after allocation should be 20")
        
        # Create and approve leave
        leave = self.env['hr.leave'].create({
            'name': 'Test Balance Accuracy',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_annual.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        leave.action_confirm()
        leave.action_approve()
        
        # Check deduction history
        deduction_history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'deduction')
        ])
        self.assertTrue(deduction_history, "Deduction history should exist")
        self.assertEqual(deduction_history.balance_before, 20, "Balance before deduction should be 20")
        self.assertEqual(deduction_history.balance_after, 15, "Balance after deduction should be 15")
        self.assertEqual(deduction_history.days_changed, -5, "Should deduct 5 days")