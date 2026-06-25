from unittest.mock import patch

from odoo.tests.common import TransactionCase, tagged


@tagged("hyc_appointment_multi_calendar", "post_install", "-at_install")
class TestCalendarAccount(TransactionCase):
    def setUp(self):
        super().setUp()
        self.user = self.env.ref("base.user_admin")
        self.Account = self.env["appointment.calendar.account"]

    def test_get_or_create_synced_is_singleton(self):
        acc1 = self.Account._amc_get_or_create_synced(self.user)
        acc2 = self.Account._amc_get_or_create_synced(self.user)
        self.assertEqual(acc1, acc2, "synced account must be a singleton per user")
        self.assertEqual(acc1.kind, "synced")
        self.assertTrue(acc1._amc_is_synced())
        self.assertEqual(acc1.provider, "google")

    def test_list_calendars_parses_items(self):
        acc = self.Account._amc_get_or_create_synced(self.user)
        payload = {"items": [{"id": "primary", "summary": "Me"}, {"id": "x@g", "summary": "X"}]}
        with patch.object(type(acc), "_amc_google_request",
                          lambda s, uri, method="GET", params=None: payload):
            cals = acc._amc_provider_list_calendars()
        self.assertEqual([c["id"] for c in cals], ["primary", "x@g"])
        self.assertEqual(cals[1]["summary"], "X")
