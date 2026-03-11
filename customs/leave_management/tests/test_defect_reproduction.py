# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
from odoo import fields
import logging

_logger = logging.getLogger(__name__)


class TestDefectReproduction(TransactionCase):
    """
    Test cases to reproduce current bugs - these should FAIL before fix
    
    Purpose: Prove that bugs exist in current implementation
    Expected: These tests will FAIL initially, PASS after fixes applied
    Execution: Run before applying bug fixes
    """

    def setUp(self):
        super(TestDefectReproduction, self).setUp()
        
        # Create test users with proper groups
        self.employee_user = self.env['res.users'].create({
            'name': 'Test Employee',
            'login': 'test_employee_defect',
            'email': 'employee.defect@test.com',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])]
        })
        
        self.hr_manager_user = self.env['res.users'].create({
            'name': 'Test HR Manager',
            'login': 'test_hr_manager_defect',
            'email': 'hrmanager.defect@test.com',
            'groups_id': [(6, 0, [
                self.env.ref('base.group_user').id,
                self.env.ref('hr_holidays.group_hr_holidays_manager').id
            ])]
        })
        
        # Create test employee
        self.employee = self.env['hr.employee'].create({
            'name': 'Test Employee Defect',
            'user_id': self.employee_user.id,
            'work_email': 'employee.defect@test.com'
        })
        
        # Create test leave types
        self.leave_type_annual = self.env['hr.leave.type'].create({
            'name': 'Test Annual Leave Defect',
            'requires_allocation': 'yes',
            'leave_validation_type': 'both',
            'affects_payroll': True,
            'payroll_percentage': 100.0,
            'max_days_per_request': 15,
            'require_attachment': False
        })
        
        self.leave_type_unpaid = self.env['hr.leave.type'].create({
            'name': 'Test Unpaid Leave Defect',
            'requires_allocation': 'no',
            'leave_validation_type': 'hr',
            'affects_payroll': True,
            'payroll_percentage': 0.0,
            'max_days_per_request': 0,
            'require_attachment': False
        })

    def create_allocation_with_workflow(self, employee, leave_type, days):
        """Create allocation using proper workflow (not direct SQL)"""
        allocation = self.env['hr.leave.allocation'].create({
            'name': f'Test Allocation - {employee.name}',
            'employee_id': employee.id,
            'holiday_status_id': leave_type.id,
            'number_of_days': days,
            'allocation_reason': 'annual'
        })
        # Use proper workflow method (this should create balance history)
        allocation.action_validate()
        return allocation

    def test_defect_001_adjustment_days_sign_error(self):
        """
        DEFECT-001: Reproduce adjustment days_changed wrong sign
        
        Expected Before Fix: days_changed = +3 (WRONG)
        Expected After Fix: days_changed = -3 (CORRECT)
        """
        # Setup: Create allocation and approved leave
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 20
        )
        
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave for Adjustment',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_annual.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        leave.action_confirm()
        leave.action_approve()
        
        # Action: Adjust leave to increase days
        wizard = self.env['hr.leave.adjust.wizard'].with_user(self.hr_manager_user).create({
            'leave_id': leave.id,
            'current_date_from': leave.date_from,
            'current_date_to': leave.date_to,
            'current_days': leave.number_of_days,
            'new_date_from': leave.date_from,
            'new_date_to': fields.Datetime.now() + timedelta(days=35),  # Increase by 3 days
            'adjustment_reason': 'Test adjustment - increase days'
        })
        wizard.action_adjust_leave()
        
        # Check: Find adjustment history
        adjustment_history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'adjustment')
        ])
        
        self.assertTrue(adjustment_history, "Adjustment history should be created")
        
        # DEFECT REPRODUCTION: Before fix, this will be +3 (wrong sign)
        # After fix, this should be -3 (correct sign for quota reduction)
        _logger.info(f"Adjustment days_changed: {adjustment_history.days_changed}")
        
        # This assertion will FAIL before fix (proving bug exists)
        # Will PASS after fix is applied
        self.assertEqual(adjustment_history.days_changed, -3,
                        "Increasing leave days should reduce quota (negative days_changed)")

    def test_defect_002_missing_quota_restoration(self):
        """
        DEFECT-002: Reproduce missing quota restoration on refuse
        
        Expected Before Fix: No restoration history (BUG)
        Expected After Fix: +5 days restoration history
        """
        # Setup: Create allocation and approved leave
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 15
        )
        
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave for Refusal',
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
        
        # Action: Refuse the approved leave
        leave.action_refuse()
        
        # Check: Look for restoration history
        restoration_history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'adjustment'),
            ('days_changed', '>', 0)  # Positive = restoration
        ])
        
        # DEFECT REPRODUCTION: Before fix, no restoration history exists
        # After fix, restoration history should be created
        self.assertTrue(restoration_history, 
                       "Quota restoration history should be created when refusing approved leave")
        self.assertEqual(restoration_history.days_changed, 5,
                        "Should restore 5 days to quota")

    def test_defect_003_single_allocation_limitation(self):
        """
        DEFECT-003: Reproduce remaining_days_display only considers 1 allocation
        
        Expected Before Fix: Shows 10 days (20-10, ignores bonus)
        Expected After Fix: Shows 15 days (25-10, includes all)
        """
        # Setup: Create multiple allocations
        annual_allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 20
        )
        bonus_allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 5
        )
        
        # Create leave request
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave Multiple Allocations',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_annual.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=39),
            'number_of_days': 10
        })
        
        # Check remaining days calculation
        # DEFECT REPRODUCTION: Before fix, only considers first allocation (20-10=10)
        # After fix, should consider all allocations (25-10=15)
        _logger.info(f"Remaining days display: {leave.remaining_days_display}")
        
        self.assertEqual(leave.remaining_days_display, 15,
                        "Should consider all allocations: 20+5-10=15 days")

    def test_defect_004_custom_time_no_effect(self):
        """
        DEFECT-004: Reproduce custom time doesn't affect duration
        
        Expected Before Fix: Duration = 2 days (ignores custom time) - CURRENT BEHAVIOR
        Expected After Fix: Duration calculated based on custom time - FUTURE FEATURE
        
        Note: This test documents current limitation, not a bug to fix immediately
        """
        # Create leave with custom time
        leave = self.env['hr.leave'].create({
            'name': 'Test Custom Time',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_unpaid.id,  # No allocation needed
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'use_custom_time': True,
            'custom_time_from': 9.0,  # 9 AM
            'custom_time_to': 17.0    # 5 PM (8 hours)
        })
        
        # Verify custom time fields are stored
        self.assertTrue(leave.use_custom_time, "Custom time should be enabled")
        self.assertEqual(leave.custom_time_from, 9.0, "Custom time from should be stored")
        self.assertEqual(leave.custom_time_to, 17.0, "Custom time to should be stored")
        
        # CURRENT BEHAVIOR: Duration ignores custom time (this is documented limitation)
        # If custom time was implemented: 2 days * 8 hours = 16 hours = 2 days
        # But currently it calculates based on calendar days
        _logger.info(f"Leave duration with custom time: {leave.number_of_days}")
        
        # This documents current behavior (not a bug, but a feature not implemented)
        self.assertTrue(leave.number_of_days > 0, 
                       "Duration should be calculated (currently ignores custom time)")

    def test_defect_005_duplicate_history_creation(self):
        """
        DEFECT-005: Reproduce duplicate balance history creation
        
        Expected Before Fix: Multiple deduction records (BUG)
        Expected After Fix: Only 1 deduction record
        """
        # Setup: Create allocation
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 20
        )
        
        leave = self.env['hr.leave'].create({
            'name': 'Test Duplicate Prevention',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_annual.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        leave.action_confirm()
        leave.action_approve()
        
        # Simulate repeated approval call (this could happen with double-click or automation)
        try:
            leave.action_approve()  # Try to approve again
        except:
            pass  # Ignore any errors, we're testing history creation
        
        # Check: Count deduction history records
        history_count = self.env['hr.leave.balance.history'].search_count([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'deduction')
        ])
        
        # DEFECT REPRODUCTION: Before fix, might create multiple records
        # After fix, should have only 1 record
        self.assertEqual(history_count, 1, 
                        "Should have only one deduction history record")

    def test_defect_006_premature_logging(self):
        """
        DEFECT-006: Reproduce chatter logging before successful write
        
        Expected Before Fix: Message posted even on failed write
        Expected After Fix: Message only after successful write
        """
        # Create leave
        leave = self.env['hr.leave'].create({
            'name': 'Test Write Logging',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_unpaid.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        
        initial_message_count = len(leave.message_ids)
        
        # Try to write invalid data (this should fail)
        try:
            leave.write({'number_of_days': -5})  # Invalid negative days
        except:
            pass  # Expected to fail
        
        # Check messages after failed write
        failed_write_message_count = len(leave.message_ids)
        
        # Now write valid data
        leave.write({'number_of_days': 4})
        
        # Check messages after successful write
        final_message_count = len(leave.message_ids)
        
        # DEFECT REPRODUCTION: Before fix, message might be posted on failed write
        # After fix, message should only be posted after successful write
        self.assertEqual(failed_write_message_count, initial_message_count,
                        "No chatter message should be posted on failed write")
        self.assertGreater(final_message_count, initial_message_count,
                          "Chatter message should be posted after successful write")

    def test_defect_007_incorrect_leave_counting(self):
        """
        DEFECT-007: Reproduce unpaid leaves affecting quota calculation
        
        Expected Before Fix: 12 days (counts unpaid leave)
        Expected After Fix: 15 days (ignores unpaid leave)
        """
        # Setup: Create allocation for annual leave
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 20
        )
        
        # Take annual leave (has quota)
        annual_leave = self.env['hr.leave'].create({
            'name': 'Annual Leave',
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
            'name': 'Unpaid Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_unpaid.id,
            'date_from': fields.Datetime.now() + timedelta(days=45),
            'date_to': fields.Datetime.now() + timedelta(days=47),
            'number_of_days': 3
        })
        unpaid_leave.action_confirm()
        unpaid_leave.action_approve()
        
        # Refresh employee to recalculate
        self.employee.invalidate_cache()
        
        # Check total leaves remaining
        # DEFECT REPRODUCTION: Before fix, might count unpaid leave (20-5-3=12)
        # After fix, should ignore unpaid leave (20-5=15)
        _logger.info(f"Total leaves remaining: {self.employee.total_leaves_remaining}")
        
        self.assertEqual(self.employee.total_leaves_remaining, 15,
                        "Unpaid leave should not affect quota calculation: 20-5=15")

    def test_defect_008_report_overlap_issue(self):
        """
        DEFECT-008: Reproduce report missing overlapping leaves
        
        Expected Before Fix: Leave not included (BUG)
        Expected After Fix: Leave included in report
        """
        # Setup: Create allocation
        allocation = self.create_allocation_with_workflow(
            self.employee, self.leave_type_annual, 20
        )
        
        # Create overlapping leave (spans across report period)
        overlap_leave = self.env['hr.leave'].create({
            'name': 'Overlap Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type_annual.id,
            'date_from': datetime(2024, 12, 28, 8, 0, 0),  # Starts before period
            'date_to': datetime(2025, 1, 5, 18, 0, 0),     # Ends after period start
            'number_of_days': 6
        })
        overlap_leave.action_confirm()
        overlap_leave.action_approve()
        
        # Create report wizard for January 2025
        wizard = self.env['hr.leave.report.wizard'].create({
            'report_type': 'detail',
            'date_from': datetime(2025, 1, 1).date(),
            'date_to': datetime(2025, 1, 31).date(),
            'state': 'all'
        })
        
        # Generate report
        result = wizard.action_generate_report()
        
        # Get leaves from domain
        domain = result.get('domain', [])
        leaves = self.env['hr.leave'].search(domain)
        
        # DEFECT REPRODUCTION: Before fix, overlapping leave might not be included
        # After fix, overlapping leave should be included
        self.assertIn(overlap_leave, leaves,
                     "Overlapping leave should be included in report")