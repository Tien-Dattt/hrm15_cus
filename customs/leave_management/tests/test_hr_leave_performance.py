# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.tests import TransactionCase, tagged
from datetime import datetime, timedelta
import time


@tagged('post_install', '-at_install', 'student_leave', 'performance')
class TestHrLeavePerformance(TransactionCase):
    
    def setUp(self):
        super(TestHrLeavePerformance, self).setUp()
        
        # Create multiple employees
        self.employees = self.env['hr.employee']
        for i in range(10):
            self.employees |= self.env['hr.employee'].create({
                'name': f'Employee {i}',
            })
        
        # Create leave type
        self.leave_type = self.env['hr.leave.type'].create({
            'name': 'Annual Leave',
            'requires_allocation': 'yes',
        })
        
        # Create allocations
        for employee in self.employees:
            self.env['hr.leave.allocation'].create({
                'name': 'Allocation',
                'employee_id': employee.id,
                'holiday_status_id': self.leave_type.id,
                'number_of_days': 20,
                'state': 'validate',
            })
    
    def test_bulk_leave_creation_performance(self):
        """Test performance of creating multiple leaves"""
        start_time = time.time()
        
        # Create 100 leaves
        leaves = self.env['hr.leave']
        for i in range(100):
            employee = self.employees[i % len(self.employees)]
            leaves |= self.env['hr.leave'].create({
                'name': f'Leave {i}',
                'employee_id': employee.id,
                'holiday_status_id': self.leave_type.id,
                'date_from': datetime.now() + timedelta(days=i*7),
                'date_to': datetime.now() + timedelta(days=i*7+2),
            })
        
        duration = time.time() - start_time
        
        # Should complete in reasonable time (< 30 seconds)
        self.assertLess(duration, 30.0)
        print(f"\nCreated 100 leaves in {duration:.2f} seconds")
        print(f"Average: {duration/100:.3f} seconds per leave")
    
    def test_leave_search_performance(self):
        """Test performance of searching leaves"""
        # Create test data
        for i in range(200):
            employee = self.employees[i % len(self.employees)]
            self.env['hr.leave'].create({
                'name': f'Leave {i}',
                'employee_id': employee.id,
                'holiday_status_id': self.leave_type.id,
                'date_from': datetime.now() + timedelta(days=i),
                'date_to': datetime.now() + timedelta(days=i+1),
            })
        
        start_time = time.time()
        
        # Search leaves
        leaves = self.env['hr.leave'].search([
            ('employee_id', 'in', self.employees.ids),
            ('state', '=', 'draft')
        ])
        
        duration = time.time() - start_time
        
        # Should complete quickly (< 1 second)
        self.assertLess(duration, 1.0)
        print(f"\nSearched {len(leaves)} leaves in {duration:.3f} seconds")
    
    def test_balance_history_query_performance(self):
        """Test performance of balance history queries"""
        # Create leaves to generate history
        for i in range(50):
            employee = self.employees[i % len(self.employees)]
            leave = self.env['hr.leave'].create({
                'name': f'Leave {i}',
                'employee_id': employee.id,
                'holiday_status_id': self.leave_type.id,
                'date_from': datetime.now() + timedelta(days=i),
                'date_to': datetime.now() + timedelta(days=i+1),
            })
            leave.action_confirm()
            leave.action_approve()
        
        start_time = time.time()
        
        # Query balance history
        for employee in self.employees:
            history = self.env['hr.leave.balance.history'].search([
                ('employee_id', '=', employee.id),
            ])
        
        duration = time.time() - start_time
        
        # Should complete quickly
        self.assertLess(duration, 2.0)
        print(f"\nQueried balance history for {len(self.employees)} employees in {duration:.3f} seconds")
    
    def test_computed_field_performance(self):
        """Test performance of computed fields"""
        # Create leaves
        leaves = self.env['hr.leave']
        for i in range(50):
            employee = self.employees[i % len(self.employees)]
            leaves |= self.env['hr.leave'].create({
                'name': f'Leave {i}',
                'employee_id': employee.id,
                'holiday_status_id': self.leave_type.id,
                'date_from': datetime.now() + timedelta(days=i),
                'date_to': datetime.now() + timedelta(days=i+1),
            })
        
        start_time = time.time()
        
        # Access computed field
        for leave in leaves:
            _ = leave.remaining_days_display
        
        duration = time.time() - start_time
        
        # Should complete quickly
        self.assertLess(duration, 5.0)
        print(f"\nComputed remaining_days_display for {len(leaves)} leaves in {duration:.3f} seconds")
    
    def test_workflow_performance(self):
        """Test performance of complete workflow"""
        start_time = time.time()
        
        # Create and approve 50 leaves
        for i in range(50):
            employee = self.employees[i % len(self.employees)]
            leave = self.env['hr.leave'].create({
                'name': f'Leave {i}',
                'employee_id': employee.id,
                'holiday_status_id': self.leave_type.id,
                'date_from': datetime.now() + timedelta(days=i*7),
                'date_to': datetime.now() + timedelta(days=i*7+1),
            })
            leave.action_confirm()
            leave.action_approve()
        
        duration = time.time() - start_time
        
        # Should complete in reasonable time
        self.assertLess(duration, 60.0)
        print(f"\nCompleted workflow for 50 leaves in {duration:.2f} seconds")
        print(f"Average: {duration/50:.3f} seconds per leave")
    
    def test_report_generation_performance(self):
        """Test performance of report generation"""
        # Create test data
        for i in range(100):
            employee = self.employees[i % len(self.employees)]
            leave = self.env['hr.leave'].create({
                'name': f'Leave {i}',
                'employee_id': employee.id,
                'holiday_status_id': self.leave_type.id,
                'date_from': datetime.now() + timedelta(days=i),
                'date_to': datetime.now() + timedelta(days=i+1),
                'state': 'validate',
            })
        
        start_time = time.time()
        
        # Generate report data
        report_data = self.env['hr.leave.report'].search([
            ('employee_id', 'in', self.employees.ids)
        ])
        
        duration = time.time() - start_time
        
        # Should complete quickly
        self.assertLess(duration, 2.0)
        print(f"\nGenerated report for {len(report_data)} records in {duration:.3f} seconds")
