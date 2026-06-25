from datetime import datetime
from unittest.mock import patch

from odoo.tests.common import TransactionCase, tagged

from .common import mock_do_request


@tagged("hyc_appointment_multi_calendar", "post_install", "-at_install")
class TestFreeBusyClient(TransactionCase):
    def setUp(self):
        super().setUp()
        self.user = self.env.ref("base.user_admin")
        self.account = self.env["appointment.calendar.account"]._amc_get_or_create_synced(self.user)
        p = patch.object(type(self.account), "_amc_access_token",
                         lambda s, force_refresh=False: "tok")
        p.start()
        self.addCleanup(p.stop)

    def test_freebusy_parses_busy_intervals(self):
        payload = {"calendars": {"cal-a": {"busy": [
            {"start": "2026-07-01T17:00:00Z", "end": "2026-07-01T18:00:00Z"},
        ]}}}
        start, end = datetime(2026, 7, 1, 0, 0), datetime(2026, 7, 2, 0, 0)
        with mock_do_request(self.env, payload):
            busy = self.account._amc_provider_freebusy(["cal-a"], start, end)
        self.assertEqual(busy["cal-a"], [(datetime(2026, 7, 1, 17, 0), datetime(2026, 7, 1, 18, 0))])

    def test_busy_is_cached_within_ttl(self):
        getattr(self.env.registry, "_amc_busy_cache", {}).clear()
        payload = {"calendars": {"cal-a": {"busy": []}}}
        start, end = datetime(2026, 7, 1, 0, 0), datetime(2026, 7, 2, 0, 0)
        with mock_do_request(self.env, payload):
            with patch.object(type(self.account), "_amc_provider_freebusy",
                              wraps=self.account._amc_provider_freebusy) as spy:
                self.account._amc_busy(["cal-a"], start, end)
                self.account._amc_busy(["cal-a"], start, end)
                self.assertEqual(spy.call_count, 1, "second call within TTL must hit cache")
