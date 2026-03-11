# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
from odoo import fields
import logging

_logger = logging.getLogger(__name__)


class TestBugFixes(TransactionCase):
    """Test cases to verify all identified bugs have been fixed"""

    def setUp(self):
        super(TestBugFixes, self).setUp()
        
        # Create test users
        self.employee_user = self.env['res.users'].create({
            'name': 'Test Employee',
            'login': 'test_employee',
            'email': 'employee@test.com',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])]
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
        
        # Create test employee
        self.employee = self.env['hr.employee'].create({
            'name': 'Test Employee',
            'user_id': self.employee_user.id,
            'work_email': 'employee@test.com'
        })
        
        # Create test leave type
        self.leave_type = self.env['hr.leave.type'].create({
            'name': 'Test Annual Leave',
            'requires_allocation': 'yes',
            'leave_validation_type': 'both',
            'affects_payroll': True,
            'payroll_percentage': 100.0,
            'max_days_per_request': 15,
            'require_attachment': False
        })
        
        # Create test allocation
        self.allocation = self.env['hr.leave.allocation'].create({
            'name': 'Test Allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'number_of_days': 20,
            'state': 'validate',
            'allocation_reason': 'annual'
        })

    def test_bug_001_adjustment_days_calculation(self):
        """Test BUG-001: Sai dấu days_changed trong adjustment"""
        # Create and approve a leave
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave for Adjustment',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        leave.action_confirm()
        leave.action_approve()
        
        # Create adjustment wizard
        wizard = self.env['hr.leave.adjust.wizard'].with_user(self.hr_manager_user).create({
            'leave_id': leave.id,
            'current_date_from': leave.date_from,
            'current_date_to': leave.date_to,
            'current_days': leave.number_of_days,
            'new_date_from': leave.date_from,
            'new_date_to': fields.Datetime.now() + timedelta(days=35),  # Increase by 3 days
            'adjustment_reason': 'Test adjustment - increase days'
        })
        
        # Execute adjustment
        wizard.action_adjust_leave()
        
        # Check balance history
        history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'adjustment')
        ])
        
        self.assertTrue(history, "Balance history should be created for adjustment")
        # When increasing leave days, days_changed should be negative (reducing quota)
        self.assertTrue(history.days_changed < 0, 
                       f"Adjustment should show negative days_changed, got {history.days_changed}")

    def test_bug_002_quota_restoration_on_refuse(self):
        """Test BUG-002: Không hoàn quota khi refuse/cancel"""
        # Create and approve a leave
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave for Refusal',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        leave.action_confirm()
        leave.action_approve()
        
        # Check initial balance history (deduction)
        deduction_history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'deduction')
        ])
        self.assertTrue(deduction_history, "Deduction history should exist")
        self.assertEqual(deduction_history.days_changed, -5, "Should deduct 5 days")
        
        # Refuse the approved leave
        leave.action_refuse()
        
        # Check restoration history
        restoration_history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'adjustment')
        ])
        self.assertTrue(restoration_history, "Restoration history should be created")
        self.assertEqual(restoration_history.days_changed, 5, "Should restore 5 days")

    def test_bug_003_multiple_allocations_calculation(self):
        """Test BUG-003: remaining_days_display chỉ lấy 1 allocation"""
        # Create additional allocation for same employee and leave type
        bonus_allocation = self.env['hr.leave.allocation'].create({
            'name': 'Bonus Allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'number_of_days': 5,
            'state': 'validate',
            'allocation_reason': 'bonus'
        })
        
        # Create leave request
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave Multiple Allocations',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=39),
            'number_of_days': 10
        })
        
        # Check remaining days calculation considers both allocations
        # Total allocated: 20 (original) + 5 (bonus) = 25
        # Requesting: 10 days
        # Should remain: 25 - 10 = 15
        self.assertEqual(leave.remaining_days_display, 15,
                        f"Should show 15 remaining days, got {leave.remaining_days_display}")

    def test_bug_004_custom_time_feature_status(self):
        """Test BUG-004: Custom time không tác động duration"""
        # Create leave with custom time
        leave = self.env['hr.leave'].create({
            'name': 'Test Custom Time',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'use_custom_time': True,
            'custom_time_from': 9.0,
            'custom_time_to': 17.0
        })
        
        # Verify custom time fields are stored
        self.assertTrue(leave.use_custom_time, "Custom time should be enabled")
        self.assertEqual(leave.custom_time_from, 9.0, "Custom time from should be stored")
        self.assertEqual(leave.custom_time_to, 17.0, "Custom time to should be stored")
        
        # Verify duration calculation ignores custom time (feature not implemented)
        # This should calculate based on calendar, not custom time
        self.assertTrue(leave.number_of_days > 0, "Duration should be calculated normally")

    def test_bug_005_duplicate_history_prevention(self):
        """Test BUG-005: Duplicate balance history"""
        # Create and approve leave
        leave = self.env['hr.leave'].create({
            'name': 'Test Duplicate Prevention',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        leave.action_confirm()
        leave.action_approve()
        
        # Try to approve again (simulate double-click)
        leave.action_approve()
        
        # Check only one deduction history exists
        history_count = self.env['hr.leave.balance.history'].search_count([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'deduction')
        ])
        self.assertEqual(history_count, 1, "Should have only one deduction history record")

    def test_bug_006_write_method_logging(self):
        """Test BUG-006: Log chatter trước super().write()"""
        # Create leave
        leave = self.env['hr.leave'].create({
            'name': 'Test Write Logging',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        
        initial_message_count = len(leave.message_ids)
        
        # Update leave with valid data
        new_date_from = fields.Datetime.now() + timedelta(days=35)
        leave.write({'date_from': new_date_from})
        
        # Check that message was posted after successful write
        final_message_count = len(leave.message_ids)
        self.assertGreater(final_message_count, initial_message_count,
                          "Chatter message should be posted after successful write")

    def test_bug_007_leave_type_filtering(self):
        """Test BUG-007: total_leaves_remaining tính sai"""
        # Create unpaid leave type (no allocation required)
        unpaid_leave_type = self.env['hr.leave.type'].create({
            'name': 'Test Unpaid Leave',
            'requires_allocation': 'no',
            'leave_validation_type': 'both',
            'affects_payroll': True,
            'payroll_percentage': 0.0
        })
        
        # Take some annual leave (has quota)
        annual_leave = self.env['hr.leave'].create({
            'name': 'Annual Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=34),
            'number_of_days': 5
        })
        annual_leave.action_confirm()
        annual_leave.action_approve()
        
        # Take some unpaid leave (no quota)
        unpaid_leave = self.env['hr.leave'].create({
            'name': 'Unpaid Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': unpaid_leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=45),
            'date_to': fields.Datetime.now() + timedelta(days=47),
            'number_of_days': 3
        })
        unpaid_leave.action_confirm()
        unpaid_leave.action_approve()
        
        # Refresh employee to recalculate
        self.employee.invalidate_cache()
        
        # Check that unpaid leave doesn't affect quota calculation
        # Should be 20 (allocated) - 5 (annual leave) = 15
        # Unpaid leave (3 days) should NOT be counted
        self.assertEqual(self.employee.total_leaves_remaining, 15,
                        f"Should be 15 remaining (unpaid not counted), got {self.employee.total_leaves_remaining}")

    def test_bug_008_report_date_overlap(self):
        """Test BUG-008: Wizard report filter không xử lý overlap"""
        # Create leave that overlaps with report period
        overlap_leave = self.env['hr.leave'].create({
            'name': 'Overlap Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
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
        
        # Check that overlapping leave is included
        self.assertIn(overlap_leave, leaves,
                     "Overlapping leave should be included in report")

    def test_bug_009_email_templates(self):
        """Test BUG-009: Mail templates không tồn tại"""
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
        
        # Test email sending (without actually sending)
        leave = self.env['hr.leave'].create({
            'name': 'Test Email',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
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

    def test_bug_010_balance_history_timeline(self):
        """Test BUG-010: Balance history timeline limitation (Documentation test)"""
        # This is a design limitation that's now documented
        # Test that balance history is created with current timestamp
        leave = self.env['hr.leave'].create({
            'name': 'Timeline Test',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        leave.action_confirm()
        leave.action_approve()
        
        history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', leave.id),
            ('change_type', '=', 'deduction')
        ])
        
        # Verify history date is today (not leave date)
        self.assertEqual(history.date, fields.Date.context_today(self.env.user),
                        "History date should be creation date (current limitation)")

    def test_bug_011_attachment_ownership(self):
        """Test BUG-011: Attachment ownership không chặt chẽ"""
        # Create leave requiring attachment
        sick_leave_type = self.env['hr.leave.type'].create({
            'name': 'Test Sick Leave',
            'requires_allocation': 'yes',
            'require_attachment': True
        })
        
        leave = self.env['hr.leave'].create({
            'name': 'Sick Leave Test',
            'employee_id': self.employee.id,
            'holiday_status_id': sick_leave_type.id,
            'date_from': fields.Datetime.now() + timedelta(days=30),
            'date_to': fields.Datetime.now() + timedelta(days=32),
            'number_of_days': 3
        })
        
        # Create attachment belonging to another model
        other_attachment = self.env['ir.attachment'].create({
            'name': 'other_file.pdf',
            'res_model': 'res.partner',
            'res_id': 1,
            'datas': 'dGVzdA=='  # base64 encoded 'test'
        })
        
        # Try to assign attachment from another model (should fail)
        with self.assertRaises(ValidationError):
            leave.write({'attachment_ids': [(6, 0, [other_attachment.id])]})

    def test_bug_012_cron_cleanup_archive(self):
        """Test BUG-012: Cron cleanup xóa cứng"""
        # Create old balance history record
        old_history = self.env['hr.leave.balance.history'].create({
            'employee_id': self.employee.id,
            'leave_type_id': self.leave_type.id,
            'change_type': 'allocation',
            'days_changed': 20,
            'date': fields.Date.today() - timedelta(days=365 * 6),  # 6 years old
            'description': 'Old allocation'
        })
        
        # Run cleanup
        self.env['hr.leave.balance.history'].cron_cleanup_old_balance_history()
        
        # Check record is archived, not deleted
        old_history.refresh()
        self.assertFalse(old_history.active, "Old record should be archived")
        self.assertTrue(old_history.exists(), "Old record should still exist")

    def test_bug_013_xpath_maintenance_documentation(self):
        """Test BUG-013: XPath maintenance risk (Documentation test)"""
        # This is a documentation improvement
        # Test that views can be loaded without error
        try:
            # Try to load the view
            view = self.env.ref('leave_management.hr_leave_view_form_inherit')
            self.assertTrue(view, "Custom view should load successfully")
            
            # Try to render the view
            arch = view.arch
            self.assertTrue(arch, "View architecture should be valid")
            
        except Exception as e:
            self.fail(f"View should load without XPath errors: {e}")