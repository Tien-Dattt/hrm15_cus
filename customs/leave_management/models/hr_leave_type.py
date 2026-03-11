# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class HrLeaveType(models.Model):
    _inherit = 'hr.leave.type'
    
    # Payroll integration
    affects_payroll = fields.Boolean(
        string='Affects Payroll',
        default=True,
        help='If checked, this leave type will affect salary calculation'
    )
    payroll_percentage = fields.Float(
        string='Payroll Percentage',
        default=100.0,
        help='Percentage of salary to pay during this leave (100 = full salary)'
    )
    
    # Limits
    max_days_per_request = fields.Float(
        string='Max Days Per Request',
        help='Maximum number of days that can be requested at once (0 = no limit)'
    )
    
    # Approval
    require_attachment = fields.Boolean(
        string='Require Attachment',
        help='Require employees to attach supporting documents'
    )
    
    @api.constrains('payroll_percentage')
    def _check_payroll_percentage(self):
        """Validate payroll percentage"""
        for leave_type in self:
            if not (0 <= leave_type.payroll_percentage <= 100):
                raise ValidationError(
                    _('Payroll percentage must be between 0 and 100')
                )
