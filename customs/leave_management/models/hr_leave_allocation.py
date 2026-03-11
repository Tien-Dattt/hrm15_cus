# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import models, fields, api, _


class HrLeaveAllocation(models.Model):
    _inherit = 'hr.leave.allocation'
    
    # Tracking
    allocation_reason = fields.Selection([
        ('annual', 'Annual Allocation'),
        ('adjustment', 'Manual Adjustment'),
        ('carry_forward', 'Carry Forward from Previous Year'),
        ('bonus', 'Bonus Allocation'),
    ], string='Allocation Reason', default='annual')
    
    notes = fields.Text(string='Notes')
    
    def action_validate(self):
        """Override to create balance history"""
        res = super(HrLeaveAllocation, self).action_validate()
        
        # Create balance history for validated allocations
        for allocation in self:
            # Check if balance history already exists to prevent duplicates
            existing_history = self.env['hr.leave.balance.history'].search([
                ('allocation_id', '=', allocation.id),
                ('change_type', '=', 'allocation')
            ], limit=1)
            
            if not existing_history:
                self.env['hr.leave.balance.history'].create({
                    'employee_id': allocation.employee_id.id,
                    'leave_type_id': allocation.holiday_status_id.id,
                    'allocation_id': allocation.id,
                    'change_type': 'allocation',
                    'days_changed': allocation.number_of_days,
                    'date': fields.Date.today(),
                    'description': _('Allocation: %s - %s') % (
                        allocation.name,
                        dict(allocation._fields['allocation_reason'].selection).get(
                            allocation.allocation_reason, allocation.allocation_reason
                        )
                    ),
                })
        
        return res
