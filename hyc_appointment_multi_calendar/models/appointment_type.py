import logging

from odoo import fields, models

_logger = logging.getLogger(__name__)


class AppointmentType(models.Model):
    _inherit = "appointment.type"

    amc_external_calendar_ids = fields.One2many(
        "appointment.external.calendar", "appointment_type_id", string="Availability Calendars")

    def amc_action_refresh_calendars(self):
        """Button: pull the current user's Google calendars into this type's list (inactive by default)."""
        self.ensure_one()
        account = self.env["appointment.calendar.account"]._amc_get_or_create_synced(self.env.user)
        Cal = self.env["appointment.external.calendar"]
        existing = {line.calendar_id: line for line in Cal.search(
            [("appointment_type_id", "=", self.id), ("account_id", "=", account.id)])}
        for item in account._amc_provider_list_calendars():
            if item["id"] in existing:
                existing[item["id"]].calendar_name = item["summary"]
            else:
                Cal.create({"appointment_type_id": self.id, "account_id": account.id,
                            "calendar_id": item["id"], "calendar_name": item["summary"], "enabled": False})
        return True

    # ----------------------------------------------------- availability override
    def _slot_availability_prepare_users_values(self, staff_users, start_dt, end_dt):
        values = super()._slot_availability_prepare_users_values(staff_users, start_dt, end_dt)
        values["amc_type_busy"] = self._amc_collect_type_busy(start_dt, end_dt)
        return values

    def _amc_collect_type_busy(self, start_dt, end_dt):
        """Busy intervals from THIS appointment type's calendars, as [(start_naive_utc, stop_naive_utc)].

        Fail-open: any account error is logged + flagged on the account, never raised
        (unless the fail_closed system param is set, which blocks the whole window)."""
        self.ensure_one()
        intervals = []
        start_naive = start_dt.replace(tzinfo=None)
        end_naive = end_dt.replace(tzinfo=None)
        fail_closed = self._amc_fail_closed()
        for account, lines in self.amc_external_calendar_ids.filtered("enabled").grouped("account_id").items():
            cal_ids = lines.mapped("calendar_id")
            try:
                busy_by_cal = account._amc_busy(cal_ids, start_naive, end_naive)
            except Exception as err:  # noqa: BLE001 - fail open, never break booking
                _logger.warning("hyc_appointment_multi_calendar: Free/Busy failed for account %s: %s",
                                account.id, err)
                account._amc_flag_error(str(err))
                if fail_closed:
                    intervals.append((start_naive, end_naive))
                continue
            account._amc_clear_error()
            for cal_intervals in busy_by_cal.values():
                intervals.extend(cal_intervals)
        return intervals

    def _amc_fail_closed(self):
        return self.env["ir.config_parameter"].sudo().get_param(
            "hyc_appointment_multi_calendar.fail_closed", "False") == "True"

    def _slot_availability_is_user_available(self, slot, staff_user, availability_values, asked_capacity=1):
        available = super()._slot_availability_is_user_available(
            slot, staff_user, availability_values, asked_capacity)
        if not available:
            return False
        slot_start, slot_stop = slot["UTC"][0], slot["UTC"][1]
        for b_start, b_stop in (availability_values.get("amc_type_busy") or []):
            if b_start < slot_stop and b_stop > slot_start:  # overlap
                return False
        return True
