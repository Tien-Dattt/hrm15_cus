# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'Leave Management System',
    'version': '2.0.1.0.0',
    'category': 'Human Resources/Time Off',
    'summary': 'Enhanced leave management system for students/employees',
    'description': """
Leave Management System
================================

This module extends Odoo's base hr_holidays module with additional features:

* Custom time selection for multi-day leaves
* Leave location tracking
* Attachment support for leave requests
* Balance history tracking
* Adjust approved leaves (HR Manager only)
* Enhanced reporting capabilities
* Detailed leave balance history

This is a thesis project demonstrating Odoo development best practices.
""",
    'author': 'Intern Developer',
    'license': 'LGPL-3',
    'depends': [
        'hr',
        'hr_holidays',
        'calendar',
        'resource',
        'mail',
    ],
    'data': [
        # Data
        'data/hr_leave_type_data.xml',
        'data/mail_template_data.xml',
        'data/ir_cron_data.xml',

        # Security (after models are loaded)
        'security/ir.model.access.csv',
        'security/hr_leave_security.xml',

        # Views
        'views/hr_leave_views.xml',
        'views/hr_leave_type_views.xml',
        'views/hr_leave_allocation_views.xml',
        'views/hr_employee_views.xml',
        'views/hr_leave_balance_history_views.xml',
        'views/menu_views.xml',

        # Wizards
        'wizards/hr_leave_adjust_wizard_views.xml',
        'wizards/hr_leave_report_wizard_views.xml',

        # Reports
        'reports/hr_leave_report_templates.xml',
    ],
    'demo': [
        # Simple Demo Data (compatible with all Odoo 15 configurations)
        'data/demo_data_simple.xml',
        'data/demo_leave_types_simple.xml',
        'data/demo_allocations_simple.xml',
        'data/demo_leaves_simple.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}
