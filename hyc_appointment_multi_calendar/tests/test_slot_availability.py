from datetime import datetime, timedelta
from unittest.mock import patch

from odoo.tests.common import TransactionCase, tagged


@tagged("hyc_appointment_multi_calendar", "post_install", "-at_install")
class TestSlotAvailability(TransactionCase):
    def setUp(self):
        super().setUp()
        self.user = self.env.ref("base.user_admin")
        self.account = self.env["appointment.calendar.account"]._amc_get_or_create_synced(self.user)
        self.apt = self.env["appointment.type"].create({
            "name": "AMC Test", "appointment_tz": "UTC", "appointment_duration": 1.0,
            "schedule_based_on": "users", "staff_user_ids": [(6, 0, self.user.ids)]})
        self.env["appointment.external.calendar"].create({
            "appointment_type_id": self.apt.id, "account_id": self.account.id,
            "calendar_id": "ext@g", "enabled": True})

    def _slot(self, start):
        return {"slot": self.env["appointment.slot"], "UTC": (start, start + timedelta(hours=1))}

    def _values(self, busy_intervals):
        fake = {self.account.id: {"ext@g": busy_intervals}}
        with patch.object(type(self.account), "_amc_busy",
                          lambda s, ids, a, b: fake.get(s.id, {})):
            return self.apt._slot_availability_prepare_users_values(
                self.user, datetime(2026, 7, 1), datetime(2026, 7, 2))

    def test_external_busy_blocks_slot(self):
        bs = datetime(2026, 7, 1, 17, 0)
        values = self._values([(bs, bs + timedelta(hours=1))])
        self.assertFalse(self.apt._slot_availability_is_user_available(self._slot(bs), self.user, values))

    def test_free_slot_available(self):
        values = self._values([])
        self.assertTrue(self.apt._slot_availability_is_user_available(
            self._slot(datetime(2026, 7, 1, 9, 0)), self.user, values))

    def test_fetch_error_fails_open_and_flags(self):
        def boom(*a, **k):
            raise RuntimeError("token revoked")
        with patch.object(type(self.account), "_amc_busy", boom):
            values = self.apt._slot_availability_prepare_users_values(
                self.user, datetime(2026, 7, 1), datetime(2026, 7, 2))
        self.assertTrue(self.apt._slot_availability_is_user_available(
            self._slot(datetime(2026, 7, 1, 9, 0)), self.user, values))
        self.assertEqual(self.account.token_status, "error")
        self.assertIn("token revoked", self.account.last_error)

    def test_refresh_populates_type_calendars(self):
        listing = [{"id": "primary", "summary": "Me"}, {"id": "wc@x", "summary": "WC"}]
        with patch.object(self.env["appointment.calendar.account"].__class__,
                          "_amc_provider_list_calendars", lambda s: listing):
            self.apt.amc_action_refresh_calendars()
        cals = self.env["appointment.external.calendar"].search(
            [("appointment_type_id", "=", self.apt.id)])
        self.assertTrue({"primary", "wc@x"} <= set(cals.mapped("calendar_id")))
        # discovered calendars are added disabled (opt-in)
        self.assertFalse(any(cals.filtered(lambda c: c.calendar_id in ("primary", "wc@x")).mapped("enabled")))
