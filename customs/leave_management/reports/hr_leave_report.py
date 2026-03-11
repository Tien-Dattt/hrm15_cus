# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import models, fields, api, tools


class HrLeaveReport(models.Model):
    _name = 'hr.leave.report'
    _description = 'Leave Analysis Report'
    _auto = False
    _rec_name = 'employee_id'
    _order = 'date_from desc'
    
    employee_id = fields.Many2one('hr.employee', string='Employee', readonly=True)
    department_id = fields.Many2one('hr.department', string='Department', readonly=True)
    holiday_status_id = fields.Many2one('hr.leave.type', string='Leave Type', readonly=True)
    state = fields.Selection([
        ('draft', 'To Submit'),
        ('cancel', 'Cancelled'),
        ('confirm', 'To Approve'),
        ('refuse', 'Refused'),
        ('validate1', 'Second Approval'),
        ('validate', 'Approved')
    ], string='Status', readonly=True)
    date_from = fields.Datetime(string='Start Date', readonly=True)
    date_to = fields.Datetime(string='End Date', readonly=True)
    number_of_days = fields.Float(string='Number of Days', readonly=True)
    leave_location = fields.Char(string='Location', readonly=True)
    
    def init(self):
        """Create the view"""
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
                SELECT
                    l.id as id,
                    l.employee_id as employee_id,
                    e.department_id as department_id,
                    l.holiday_status_id as holiday_status_id,
                    l.state as state,
                    l.date_from as date_from,
                    l.date_to as date_to,
                    l.number_of_days as number_of_days,
                    l.leave_location as leave_location
                FROM hr_leave l
                LEFT JOIN hr_employee e ON l.employee_id = e.id
                WHERE l.state != 'cancel'
            )
        """ % self._table)
