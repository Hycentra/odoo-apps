from psycopg2 import IntegrityError

from odoo.tests.common import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged("hyc_appointment_multi_calendar", "post_install", "-at_install")
class TestExternalCalendar(TransactionCase):
    def setUp(self):
        super().setUp()
        self.user = self.env.ref("base.user_admin")
        self.account = self.env["appointment.calendar.account"]._amc_get_or_create_synced(self.user)
        self.apt = self.env["appointment.type"].create({
            "name": "T", "appointment_tz": "UTC", "appointment_duration": 1.0,
            "schedule_based_on": "users", "staff_user_ids": [(6, 0, self.user.ids)]})

    def test_enabled_filter_on_type(self):
        Cal = self.env["appointment.external.calendar"]
        keep = Cal.create({"appointment_type_id": self.apt.id, "account_id": self.account.id,
                           "calendar_id": "a@g", "enabled": True})
        Cal.create({"appointment_type_id": self.apt.id, "account_id": self.account.id,
                    "calendar_id": "b@g", "enabled": False})
        self.assertEqual(self.apt.amc_external_calendar_ids.filtered("enabled"), keep)
        self.assertEqual(keep.provider, "google")

    @mute_logger("odoo.sql_db")
    def test_unique_calendar_per_type(self):
        Cal = self.env["appointment.external.calendar"]
        Cal.create({"appointment_type_id": self.apt.id, "account_id": self.account.id, "calendar_id": "dup@g"})
        with self.assertRaises(IntegrityError):
            Cal.create({"appointment_type_id": self.apt.id, "account_id": self.account.id, "calendar_id": "dup@g"})
            self.env.flush_all()
