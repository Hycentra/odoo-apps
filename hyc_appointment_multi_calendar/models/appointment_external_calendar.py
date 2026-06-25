from odoo import fields, models


class AppointmentExternalCalendar(models.Model):
    _name = "appointment.external.calendar"
    _description = "External Calendar that Blocks an Appointment Type's Availability"
    _rec_name = "calendar_id"

    appointment_type_id = fields.Many2one(
        "appointment.type", string="Appointment Type", required=True, index=True, ondelete="cascade")
    account_id = fields.Many2one("appointment.calendar.account", string="Account",
                                 required=True, ondelete="cascade")
    provider = fields.Selection(related="account_id.provider", store=True)
    calendar_id = fields.Char(string="Calendar ID", required=True)
    calendar_name = fields.Char(string="Calendar Name")
    enabled = fields.Boolean(string="Block slots", default=True)

    _amc_unique_calendar = models.Constraint(
        "unique(appointment_type_id, account_id, calendar_id)",
        "This calendar is already attached to this appointment type.",
    )
