# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
import logging

_logger = logging.getLogger(__name__)


class HrLeave(models.Model):
    _inherit = 'hr.leave'
    
    # Custom time fields
    # NOTE: These fields are for future implementation
    # Currently they only store values but don't affect duration calculation
    # TODO: Implement _compute_number_of_days override to support custom time
    use_custom_time = fields.Boolean(
        string='Use Custom Time',
        default=False,
        help='Enable custom time selection for multi-day leave (Feature not yet implemented)'
    )
    custom_time_from = fields.Float(
        string='Custom Time From',
        help='Custom start time for first day (in hours, e.g., 13.5 for 13:30) - Not yet functional'
    )
    custom_time_to = fields.Float(
        string='Custom Time To',
        help='Custom end time for last day (in hours, e.g., 12.0 for 12:00) - Not yet functional'
    )
    
    # Location field
    leave_location = fields.Char(
        string='Leave Location',
        help='Where will you be during the leave?'
    )
    
    # Attachment
    attachment_ids = fields.Many2many(
        'ir.attachment',
        'hr_leave_attachment_rel',
        'leave_id',
        'attachment_id',
        string='Attachments',
        help='Attach supporting documents (medical certificate, invitation, etc.)'
    )
    
    # Computed fields
    remaining_days_display = fields.Float(
        string='Remaining Days After',
        compute='_compute_remaining_days_display',
        help='Remaining leave days if this request is approved'
    )
    
    @api.depends('holiday_status_id', 'number_of_days', 'employee_id', 'state')
    def _compute_remaining_days_display(self):
        """Calculate remaining days after this leave is approved"""
        for leave in self:
            if leave.holiday_status_id and leave.employee_id and leave.state in ['draft', 'confirm']:
                try:
                    # Get total allocated using read_group for better performance
                    alloc_result = self.env['hr.leave.allocation'].read_group(
                        domain=[
                            ('employee_id', '=', leave.employee_id.id),
                            ('holiday_status_id', '=', leave.holiday_status_id.id),
                            ('state', '=', 'validate')
                        ],
                        fields=['number_of_days:sum'],
                        groupby=[]
                    )
                    total_allocated = alloc_result[0]['number_of_days'] if alloc_result else 0.0
                    
                    # Calculate used days (excluding current leave if it's being edited)
                    domain = [
                        ('employee_id', '=', leave.employee_id.id),
                        ('holiday_status_id', '=', leave.holiday_status_id.id),
                        ('state', '=', 'validate'),
                    ]
                    if leave.id:
                        domain.append(('id', '!=', leave.id))
                    
                    used_result = self.env['hr.leave'].read_group(
                        domain=domain,
                        fields=['number_of_days:sum'],
                        groupby=[]
                    )
                    total_used = used_result[0]['number_of_days'] if used_result else 0.0
                    
                    current_remaining = total_allocated - total_used
                    leave.remaining_days_display = current_remaining - leave.number_of_days
                except Exception as e:
                    _logger.warning('Failed to compute remaining days for leave %s: %s', 
                                  leave.id, e)
                    leave.remaining_days_display = 0.0
            else:
                leave.remaining_days_display = 0.0
    
    @api.constrains('custom_time_from', 'custom_time_to', 'use_custom_time')
    def _check_custom_time_validity(self):
        """Validate custom time input"""
        for leave in self:
            if leave.use_custom_time:
                if not (0 <= leave.custom_time_from <= 24):
                    raise ValidationError(
                        _('Custom time from must be between 0 and 24')
                    )
                if not (0 <= leave.custom_time_to <= 24):
                    raise ValidationError(
                        _('Custom time to must be between 0 and 24')
                    )
                if leave.custom_time_from >= leave.custom_time_to:
                    raise ValidationError(
                        _('Custom time from must be less than custom time to')
                    )
    
    @api.constrains('attachment_ids')
    def _check_attachment_ownership(self):
        """Validate attachment ownership for security"""
        for leave in self:
            for attachment in leave.attachment_ids:
                # Check if attachment belongs to another model/record
                if attachment.res_model and attachment.res_model != 'hr.leave':
                    raise ValidationError(
                        _('Attachment "%s" belongs to another model (%s). '
                          'Please upload a new file.') % (attachment.name, attachment.res_model)
                    )
                if attachment.res_id and attachment.res_id != leave.id:
                    raise ValidationError(
                        _('Attachment "%s" belongs to another record. '
                          'Please upload a new file.') % attachment.name
                    )
    
    @api.constrains('date_from', 'date_to', 'employee_id', 'state')
    def _check_date_overlap(self):
        """Check for overlapping leaves"""
        for leave in self:
            if leave.state in ['confirm', 'validate1', 'validate']:
                domain = [
                    ('employee_id', '=', leave.employee_id.id),
                    ('state', 'in', ['confirm', 'validate1', 'validate']),
                    ('id', '!=', leave.id),
                    ('date_from', '<=', leave.date_to),
                    ('date_to', '>=', leave.date_from),
                ]
                overlapping = self.search(domain, limit=1)
                if overlapping:
                    raise ValidationError(
                        _('You cannot have 2 leaves that overlap!\n'
                          'Existing leave: %s from %s to %s') % (
                            overlapping.name,
                            overlapping.date_from,
                            overlapping.date_to
                        )
                    )
    
    def action_confirm(self):
        """Override to add validation"""
        # Validate required attachment
        for leave in self:
            if leave.holiday_status_id.require_attachment and not leave.attachment_ids:
                raise UserError(
                    _('Attachment is required for %s leave type.\n'
                      'Please attach supporting documents before submitting.') % 
                    leave.holiday_status_id.name
                )
        
        # Validate max days per request
        for leave in self:
            if leave.holiday_status_id.max_days_per_request > 0:
                if leave.number_of_days > leave.holiday_status_id.max_days_per_request:
                    raise UserError(
                        _('Cannot submit: Maximum %s days allowed for %s leave type.') % (
                            leave.holiday_status_id.max_days_per_request,
                            leave.holiday_status_id.name
                        )
                    )
        
        return super(HrLeave, self).action_confirm()
    
    def action_approve(self):
        """Override to add custom logic and create balance history"""
        _logger.info('Approving leave(s): %s', self.ids)
        
        res = super(HrLeave, self).action_approve()
        
        # Create balance history for approved leaves
        for leave in self:
            if leave.holiday_status_id.requires_allocation == 'yes':
                try:
                    # Check if balance history already exists to prevent duplicates
                    existing_history = self.env['hr.leave.balance.history'].search([
                        ('leave_id', '=', leave.id),
                        ('change_type', '=', 'deduction')
                    ], limit=1)
                    
                    if not existing_history:
                        history = self.env['hr.leave.balance.history'].create({
                            'employee_id': leave.employee_id.id,
                            'leave_type_id': leave.holiday_status_id.id,
                            'leave_id': leave.id,
                            'change_type': 'deduction',
                            'days_changed': -leave.number_of_days,
                            'date': fields.Date.context_today(self),
                            'description': _('Leave approved: %s') % leave.name,
                        })
                        _logger.info('Created balance history %s for leave %s', 
                                   history.id, leave.id)
                    else:
                        _logger.info('Balance history already exists for leave %s, skipping', 
                                   leave.id)
                except Exception as e:
                    _logger.error('Failed to create balance history for leave %s: %s', 
                                leave.id, e)
                    raise
        
        # Send custom notification
        self._send_approval_notification()
        
        return res
    
    def action_refuse(self):
        """Override to restore quota and send notification"""
        # Restore quota if leave was previously approved
        for leave in self:
            if leave.state == 'validate' and leave.holiday_status_id.requires_allocation == 'yes':
                try:
                    self.env['hr.leave.balance.history'].create({
                        'employee_id': leave.employee_id.id,
                        'leave_type_id': leave.holiday_status_id.id,
                        'leave_id': leave.id,
                        'change_type': 'adjustment',
                        'days_changed': leave.number_of_days,  # Hoàn lại quota (dương)
                        'date': fields.Date.context_today(self),
                        'description': _('Leave refused: quota restored for %s') % leave.name,
                    })
                    _logger.info('Restored quota for refused leave %s: +%s days', 
                               leave.id, leave.number_of_days)
                except Exception as e:
                    _logger.error('Failed to restore quota for refused leave %s: %s', 
                                leave.id, e)
                    # Don't block the refuse action, just log the error
        
        res = super(HrLeave, self).action_refuse()
        self._send_refusal_notification()
        return res
    
    def _send_approval_notification(self):
        """Send email notification when leave is approved"""
        try:
            template = self.env.ref(
                'leave_management.email_template_leave_approved',
                raise_if_not_found=False
            )
            if template:
                for leave in self:
                    template.send_mail(leave.id, force_send=False)
        except Exception as e:
            _logger.warning('Failed to send approval notification: %s', e)
    
    def _send_refusal_notification(self):
        """Send email notification when leave is refused"""
        try:
            template = self.env.ref(
                'leave_management.email_template_leave_refused',
                raise_if_not_found=False
            )
            if template:
                for leave in self:
                    template.send_mail(leave.id, force_send=False)
        except Exception as e:
            _logger.warning('Failed to send refusal notification: %s', e)
    
    def action_adjust_leave(self):
        """Open wizard to adjust approved leave (HR Manager only)"""
        self.ensure_one()
        
        if not self.env.user.has_group('hr_holidays.group_hr_holidays_manager'):
            raise UserError(
                _('Only HR Manager can adjust approved leaves.')
            )
        
        if self.state != 'validate':
            raise UserError(
                _('Only approved leaves can be adjusted.')
            )
        
        return {
            'type': 'ir.actions.act_window',
            'name': _('Adjust Leave'),
            'res_model': 'hr.leave.adjust.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_leave_id': self.id,
                'default_current_date_from': self.date_from,
                'default_current_date_to': self.date_to,
                'default_current_days': self.number_of_days,
            }
        }
    
    def write(self, vals):
        """Override to log changes after successful write"""
        # Store old values before write
        old_values = {}
        for leave in self:
            old_values[leave.id] = {
                'state': leave.state,
                'date_from': leave.date_from,
                'date_to': leave.date_to,
            }
        
        # Perform write first
        res = super(HrLeave, self).write(vals)
        
        # Log changes after successful write
        try:
            for leave in self:
                old_vals = old_values[leave.id]
                
                # Log state changes
                if 'state' in vals and vals['state'] != old_vals['state']:
                    self._log_state_change_after(leave, old_vals['state'], vals['state'])
                
                # Log date changes
                if ('date_from' in vals and vals['date_from'] != old_vals['date_from']) or \
                   ('date_to' in vals and vals['date_to'] != old_vals['date_to']):
                    self._log_date_change_after(leave, old_vals, vals)
        except Exception as e:
            _logger.warning('Failed to log changes for leave %s: %s', leave.id, e)
            # Don't fail the write operation for logging issues
        
        return res
    
    def _log_state_change_after(self, leave, old_state, new_state):
        """Log state change to chatter after successful write"""
        state_selection = dict(self._fields['state'].selection)
        message = _('State changed from <b>%s</b> to <b>%s</b> by %s') % (
            state_selection.get(old_state, old_state),
            state_selection.get(new_state, new_state),
            self.env.user.name
        )
        leave.message_post(body=message)
    
    def _log_date_change_after(self, leave, old_vals, new_vals):
        """Log date change to chatter after successful write"""
        old_from = old_vals['date_from']
        old_to = old_vals['date_to']
        new_from = new_vals.get('date_from', old_from)
        new_to = new_vals.get('date_to', old_to)
        
        if old_from != new_from or old_to != new_to:
            message = _(
                'Dates changed:<br/>'
                'From: <b>%s</b> → <b>%s</b><br/>'
                'To: <b>%s</b> → <b>%s</b><br/>'
                'By: %s'
            ) % (
                old_from, new_from,
                old_to, new_to,
                self.env.user.name
            )
            leave.message_post(body=message)
