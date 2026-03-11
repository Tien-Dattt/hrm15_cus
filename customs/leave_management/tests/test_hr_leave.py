# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.tests import TransactionCase, tagged
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
from freezegun import freeze_time


@tagged('post_install', '-at_install', 'student_leave')
class TestHrLeave(TransactionCase):
    
    def setUp(self):
        super(TestHrLeave, self).setUp()
        
        # Create test employee
        self.employee = self.env['hr.employee'].create({
            'name': 'Test Employee',
            'work_email': 'test@example.com',
        })
        
        # Create leave type
        self.leave_type = self.env['hr.leave.type'].create({
            'name': 'Test Leave Type',
            'requires_allocation': 'yes',
            'leave_validation_type': 'hr',
            'request_unit': 'day',
        })
        
        # Create allocation
        self.allocation = self.env['hr.leave.allocation'].create({
            'name': 'Test Allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'number_of_days': 10,
            'state': 'validate',
        })
    
    def test_create_leave_basic(self):
        """Test creating a basic leave request"""
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        
        self.assertEqual(leave.state, 'draft')
        self.assertGreater(leave.number_of_days, 0)
        self.assertEqual(leave.employee_id, self.employee)
    
    def test_leave_custom_time_validation(self):
        """Test custom time validation"""
        # Test invalid custom_time_from (negative)
        with self.assertRaises(ValidationError):
            self.env['hr.leave'].create({
                'name': 'Invalid Leave',
                'employee_id': self.employee.id,
                'holiday_status_id': self.leave_type.id,
                'date_from': datetime.now(),
                'date_to': datetime.now() + timedelta(days=1),
                'use_custom_time': True,
                'custom_time_from': -1,
                'custom_time_to': 12,
            })
        
        # Test invalid custom_time_to (> 24)
        with self.assertRaises(ValidationError):
            self.env['hr.leave'].create({
                'name': 'Invalid Leave',
                'employee_id': self.employee.id,
                'holiday_status_id': self.leave_type.id,
                'date_from': datetime.now(),
                'date_to': datetime.now() + timedelta(days=1),
                'use_custom_time': True,
                'custom_time_from': 8,
                'custom_time_to': 25,
            })
        
        # Test custom_time_from >= custom_time_to
        with self.assertRaises(ValidationError):
            self.env['hr.leave'].create({
                'name': 'Invalid Leave',
                'employee_id': self.employee.id,
                'holiday_status_id': self.leave_type.id,
                'date_from': datetime.now(),
                'date_to': datetime.now() + timedelta(days=1),
                'use_custom_time': True,
                'custom_time_from': 14,
                'custom_time_to': 12,
            })
        
        # Test valid custom time
        leave = self.env['hr.leave'].create({
            'name': 'Valid Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=1),
            'use_custom_time': True,
            'custom_time_from': 8,
            'custom_time_to': 12,
        })
        self.assertTrue(leave.id)
    
    def test_leave_overlap_validation(self):
        """Test that overlapping leaves are not allowed"""
        # Create first leave
        leave1 = self.env['hr.leave'].create({
            'name': 'Leave 1',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        leave1.action_confirm()
        
        # Try to create overlapping leave
        with self.assertRaises(ValidationError):
            leave2 = self.env['hr.leave'].create({
                'name': 'Leave 2',
                'employee_id': self.employee.id,
                'holiday_status_id': self.leave_type.id,
                'date_from': datetime.now() + timedelta(days=1),
                'date_to': datetime.now() + timedelta(days=3),
            })
            leave2.action_confirm()
    
    def test_leave_balance_check(self):
        """Test that leave balance is checked"""
        # Create leave exceeding allocation
        leave = self.env['hr.leave'].create({
            'name': 'Excessive Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=15),
        })
        
        # Should raise error when confirming
        with self.assertRaises(ValidationError):
            leave.action_confirm()
    
    def test_remaining_days_display_computation(self):
        """Test remaining days display computation"""
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        
        # Should show remaining days after approval
        self.assertIsNotNone(leave.remaining_days_display)
        # Should be less than total allocation
        self.assertLess(leave.remaining_days_display, 10)
    
    def test_leave_location_field(self):
        """Test leave location field"""
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
            'leave_location': 'Hanoi, Vietnam',
        })
        
        self.assertEqual(leave.leave_location, 'Hanoi, Vietnam')
    
    def test_leave_attachments(self):
        """Test leave attachments"""
        # Create attachment
        attachment = self.env['ir.attachment'].create({
            'name': 'Medical Certificate',
            'datas': 'test_data',
            'res_model': 'hr.leave',
        })
        
        leave = self.env['hr.leave'].create({
            'name': 'Sick Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=1),
            'attachment_ids': [(6, 0, [attachment.id])],
        })
        
        self.assertEqual(len(leave.attachment_ids), 1)
        self.assertEqual(leave.attachment_ids[0].name, 'Medical Certificate')
    
    def test_leave_state_change_logging(self):
        """Test that state changes are logged"""
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        
        # Confirm leave
        leave.action_confirm()
        
        # Check that message was posted
        messages = leave.message_ids
        self.assertTrue(any('State changed' in msg.body for msg in messages))
    
    def test_leave_date_change_logging(self):
        """Test that date changes are logged"""
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        
        # Change dates
        new_date_to = datetime.now() + timedelta(days=3)
        leave.write({'date_to': new_date_to})
        
        # Check that message was posted
        messages = leave.message_ids
        self.assertTrue(any('Dates changed' in msg.body for msg in messages))
    
    @freeze_time("2024-01-15")
    def test_leave_with_frozen_time(self):
        """Test leave creation with frozen time"""
        leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime(2024, 1, 20),
            'date_to': datetime(2024, 1, 22),
        })
        
        self.assertEqual(leave.date_from.year, 2024)
        self.assertEqual(leave.date_from.month, 1)
        self.assertEqual(leave.date_from.day, 20)
