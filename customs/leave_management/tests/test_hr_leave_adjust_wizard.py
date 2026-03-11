# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.tests import TransactionCase, tagged
from odoo.exceptions import UserError, ValidationError
from datetime import datetime, timedelta


@tagged('post_install', '-at_install', 'student_leave')
class TestHrLeaveAdjustWizard(TransactionCase):
    
    def setUp(self):
        super(TestHrLeaveAdjustWizard, self).setUp()
        
        # Create HR user
        self.hr_user = self.env['res.users'].create({
            'name': 'HR Manager',
            'login': 'hr@test.com',
            'groups_id': [(6, 0, [
                self.env.ref('hr_holidays.group_hr_holidays_manager').id
            ])]
        })
        
        # Create regular user
        self.regular_user = self.env['res.users'].create({
            'name': 'Regular User',
            'login': 'user@test.com',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])]
        })
        
        # Create employee
        self.employee = self.env['hr.employee'].create({
            'name': 'Test Employee',
        })
        
        # Create leave type
        self.leave_type = self.env['hr.leave.type'].create({
            'name': 'Annual Leave',
            'requires_allocation': 'yes',
        })
        
        # Create allocation
        self.env['hr.leave.allocation'].create({
            'name': 'Allocation',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'number_of_days': 20,
            'state': 'validate',
        })
        
        # Create and approve leave
        self.leave = self.env['hr.leave'].create({
            'name': 'Test Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=3),
        })
        self.leave.action_confirm()
        self.leave.action_approve()
    
    def test_adjust_wizard_creation(self):
        """Test creating adjust wizard"""
        wizard = self.env['hr.leave.adjust.wizard'].create({
            'leave_id': self.leave.id,
            'current_date_from': self.leave.date_from,
            'current_date_to': self.leave.date_to,
            'current_days': self.leave.number_of_days,
            'new_date_from': datetime.now() + timedelta(days=1),
            'new_date_to': datetime.now() + timedelta(days=4),
            'adjustment_reason': 'Test adjustment',
        })
        
        self.assertTrue(wizard.id)
        self.assertEqual(wizard.leave_id, self.leave)
    
    def test_adjust_wizard_date_validation(self):
        """Test date validation in wizard"""
        with self.assertRaises(ValidationError):
            wizard = self.env['hr.leave.adjust.wizard'].create({
                'leave_id': self.leave.id,
                'new_date_from': datetime.now() + timedelta(days=5),
                'new_date_to': datetime.now() + timedelta(days=2),  # Before date_from
                'adjustment_reason': 'Test',
            })
    
    def test_adjust_wizard_permission_check(self):
        """Test that only HR Manager can adjust"""
        wizard = self.env['hr.leave.adjust.wizard'].sudo(self.regular_user).create({
            'leave_id': self.leave.id,
            'new_date_from': datetime.now() + timedelta(days=1),
            'new_date_to': datetime.now() + timedelta(days=4),
            'adjustment_reason': 'Test',
        })
        
        # Should raise error for non-HR user
        with self.assertRaises(UserError):
            wizard.action_adjust_leave()
    
    def test_adjust_leave_success(self):
        """Test successful leave adjustment"""
        old_date_from = self.leave.date_from
        old_date_to = self.leave.date_to
        old_days = self.leave.number_of_days
        
        new_date_from = datetime.now() + timedelta(days=1)
        new_date_to = datetime.now() + timedelta(days=5)
        
        wizard = self.env['hr.leave.adjust.wizard'].sudo(self.hr_user).create({
            'leave_id': self.leave.id,
            'new_date_from': new_date_from,
            'new_date_to': new_date_to,
            'adjustment_reason': 'Employee requested change',
        })
        
        wizard.action_adjust_leave()
        
        # Check leave was updated
        self.leave.invalidate_cache()
        self.assertNotEqual(self.leave.date_from, old_date_from)
        self.assertNotEqual(self.leave.date_to, old_date_to)
    
    def test_adjust_creates_balance_history(self):
        """Test that adjustment creates balance history"""
        wizard = self.env['hr.leave.adjust.wizard'].sudo(self.hr_user).create({
            'leave_id': self.leave.id,
            'new_date_from': datetime.now() + timedelta(days=1),
            'new_date_to': datetime.now() + timedelta(days=4),
            'adjustment_reason': 'Test adjustment',
        })
        
        wizard.action_adjust_leave()
        
        # Check balance history
        history = self.env['hr.leave.balance.history'].search([
            ('leave_id', '=', self.leave.id),
            ('change_type', '=', 'adjustment'),
        ])
        
        self.assertEqual(len(history), 1)
        self.assertIn('adjusted', history.description.lower())
    
    def test_adjust_logs_to_chatter(self):
        """Test that adjustment is logged to chatter"""
        wizard = self.env['hr.leave.adjust.wizard'].sudo(self.hr_user).create({
            'leave_id': self.leave.id,
            'new_date_from': datetime.now() + timedelta(days=1),
            'new_date_to': datetime.now() + timedelta(days=4),
            'adjustment_reason': 'Test adjustment',
        })
        
        wizard.action_adjust_leave()
        
        # Check chatter messages
        messages = self.leave.message_ids
        self.assertTrue(any('adjusted' in msg.body.lower() for msg in messages))
    
    def test_new_days_computation(self):
        """Test that new days are computed correctly"""
        wizard = self.env['hr.leave.adjust.wizard'].create({
            'leave_id': self.leave.id,
            'new_date_from': datetime.now(),
            'new_date_to': datetime.now() + timedelta(days=5),
            'adjustment_reason': 'Test',
        })
        
        # new_days should be computed
        self.assertGreater(wizard.new_days, 0)
    
    def test_cannot_adjust_non_approved_leave(self):
        """Test that only approved leaves can be adjusted"""
        # Create draft leave
        draft_leave = self.env['hr.leave'].create({
            'name': 'Draft Leave',
            'employee_id': self.employee.id,
            'holiday_status_id': self.leave_type.id,
            'date_from': datetime.now(),
            'date_to': datetime.now() + timedelta(days=2),
        })
        
        # Try to open adjust wizard
        with self.assertRaises(UserError):
            draft_leave.action_adjust_leave()
