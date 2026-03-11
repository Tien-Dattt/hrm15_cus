# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class HrLeaveAdjustWizard(models.TransientModel):
    _name = 'hr.leave.adjust.wizard'
    _description = 'Adjust Approved Leave Wizard'
    
    leave_id = fields.Many2one(
        'hr.leave',
        string='Leave',
        required=True,
        readonly=True
    )
    employee_id = fields.Many2one(
        'hr.employee',
        related='leave_id.employee_id',
        string='Employee',
        readonly=True
    )
    leave_type_id = fields.Many2one(
        'hr.leave.type',
        related='leave_id.holiday_status_id',
        string='Leave Type',
        readonly=True
    )
    
    # Current values
    current_date_from = fields.Datetime(
        string='Current Date From',
        readonly=True
    )
    current_date_to = fields.Datetime(
        string='Current Date To',
        readonly=True
    )
    current_days = fields.Float(
        string='Current Days',
        readonly=True
    )
    
    # New values
    new_date_from = fields.Datetime(
        string='New Date From',
        required=True,
        default=lambda self: self._default_new_date_from()
    )
    new_date_to = fields.Datetime(
        string='New Date To',
        required=True,
        default=lambda self: self._default_new_date_to()
    )
    new_days = fields.Float(
        string='New Days',
        compute='_compute_new_days',
        store=True
    )
    
    adjustment_reason = fields.Text(
        string='Adjustment Reason',
        required=True
    )
    
    def _default_new_date_from(self):
        """Default to current date_from"""
        if self.env.context.get('default_current_date_from'):
            return self.env.context['default_current_date_from']
        return fields.Datetime.now()
    
    def _default_new_date_to(self):
        """Default to current date_to"""
        if self.env.context.get('default_current_date_to'):
            return self.env.context['default_current_date_to']
        return fields.Datetime.now()
    
    @api.depends('new_date_from', 'new_date_to', 'employee_id')
    def _compute_new_days(self):
        """Calculate new number of days"""
        for wizard in self:
            if wizard.new_date_from and wizard.new_date_to and wizard.employee_id:
                # Use the same calculation method as hr.leave
                calendar = wizard.employee_id.resource_calendar_id or self.env.company.resource_calendar_id
                if calendar:
                    work_data = calendar._get_work_days_data_batch(
                        wizard.new_date_from,
                        wizard.new_date_to,
                        compute_leaves=True,
                        domain=[('resource_id', '=', wizard.employee_id.resource_id.id)]
                    )
                    wizard.new_days = work_data[wizard.employee_id.resource_id.id]['days']
                else:
                    wizard.new_days = 0
            else:
                wizard.new_days = 0
    
    @api.constrains('new_date_from', 'new_date_to')
    def _check_dates(self):
        """Validate new dates"""
        for wizard in self:
            if wizard.new_date_from >= wizard.new_date_to:
                raise ValidationError(
                    _('New start date must be before new end date')
                )
    
    def action_adjust_leave(self):
        """Adjust the leave with new dates"""
        self.ensure_one()
        
        if not self.env.user.has_group('hr_holidays.group_hr_holidays_manager'):
            raise UserError(
                _('Only HR Manager can adjust approved leaves.')
            )
        
        leave = self.leave_id
        
        # Store old values for logging
        old_date_from = leave.date_from
        old_date_to = leave.date_to
        old_days = leave.number_of_days
        
        # Calculate difference in days
        days_difference = self.new_days - old_days
        
        # Update leave
        leave.write({
            'date_from': self.new_date_from,
            'date_to': self.new_date_to,
        })
        
        # Create balance history for adjustment
        # Note: days_changed is negative because increasing leave days means reducing quota
        # If new_days > old_days (increase leave), days_changed should be negative (reduce quota)
        # If new_days < old_days (decrease leave), days_changed should be positive (restore quota)
        self.env['hr.leave.balance.history'].create({
            'employee_id': leave.employee_id.id,
            'leave_type_id': leave.holiday_status_id.id,
            'leave_id': leave.id,
            'change_type': 'adjustment',
            'days_changed': -days_difference,  # Đảo dấu vì đây là adjustment của leave (deduction)
            'date': fields.Date.today(),
            'description': _('Leave adjusted: %s\nReason: %s\nOld: %s to %s (%s days)\nNew: %s to %s (%s days)\nQuota impact: %s days') % (
                leave.name,
                self.adjustment_reason,
                old_date_from,
                old_date_to,
                old_days,
                self.new_date_from,
                self.new_date_to,
                self.new_days,
                -days_difference
            ),
        })
        
        # Log to chatter
        message = _(
            '<b>Leave Adjusted by %s</b><br/>'
            'Reason: %s<br/>'
            '<b>Old:</b> %s to %s (%s days)<br/>'
            '<b>New:</b> %s to %s (%s days)<br/>'
            '<b>Difference:</b> %s days'
        ) % (
            self.env.user.name,
            self.adjustment_reason,
            old_date_from,
            old_date_to,
            old_days,
            self.new_date_from,
            self.new_date_to,
            self.new_days,
            days_difference
        )
        leave.message_post(body=message)
        
        # Send notification to employee
        self._send_adjustment_notification(leave)
        
        return {'type': 'ir.actions.act_window_close'}
    
    def _send_adjustment_notification(self, leave):
        """Send email notification about adjustment"""
        try:
            template = self.env.ref(
                'leave_management.email_template_leave_adjusted',
                raise_if_not_found=False
            )
            if template:
                template.send_mail(leave.id, force_send=False)
        except Exception as e:
            import logging
            _logger = logging.getLogger(__name__)
            _logger.warning('Failed to send adjustment notification: %s', e)
