import json
import time
from datetime import datetime

import pytz
import requests

from odoo import api, fields, models

GOOGLE_TOKEN_ENDPOINT = "https://accounts.google.com/o/oauth2/token"


class AppointmentCalendarAccount(models.Model):
    _name = "appointment.calendar.account"
    _description = "External Calendar Account for Appointment Availability"

    user_id = fields.Many2one("res.users", string="User", required=True, ondelete="cascade", index=True)
    provider = fields.Selection([("google", "Google")], default="google", required=True)
    name = fields.Char(default="My Google Calendar")
    # 'synced' reuses the user's existing google_calendar OAuth token; 'external' has its own refresh_token.
    kind = fields.Selection([("synced", "Use my synced Google"), ("external", "Connected account")],
                            default="synced", required=True)
    refresh_token = fields.Char(groups="base.group_system")
    token_status = fields.Selection([("ok", "OK"), ("needs_reauth", "Needs Reconnect"), ("error", "Error")],
                                    default="ok")
    last_error = fields.Char()

    def _amc_is_synced(self):
        self.ensure_one()
        return self.kind == "synced"

    @api.model
    def _amc_get_or_create_synced(self, user):
        account = self.search([("user_id", "=", user.id), ("kind", "=", "synced")], limit=1)
        if not account:
            account = self.create({"user_id": user.id, "kind": "synced", "provider": "google"})
        return account

    # ------------------------------------------------------------------ token
    def _amc_access_token(self, force_refresh=False):
        """Return a usable Google access token. force_refresh re-mints it even if
        Odoo thinks the cached one is still valid (handles stale validity / revocation)."""
        self.ensure_one()
        if self._amc_is_synced():
            settings = self.user_id.sudo().res_users_settings_id
            if not settings or not settings.google_calendar_rtoken:
                raise ValueError("Google Calendar is not connected for %s." % self.user_id.display_name)
            if force_refresh:
                settings._refresh_google_calendar_token()
                return settings.google_calendar_token
            return self.user_id.sudo()._get_google_calendar_token()
        return self._amc_refresh_external_token()

    def _amc_refresh_external_token(self):
        """Exchange the stored refresh token for an access token (external accounts)."""
        self.ensure_one()
        rtoken = self.sudo().refresh_token
        if not rtoken:
            raise ValueError("No refresh token stored for account %s." % self.name)
        ICP = self.env["ir.config_parameter"].sudo()
        data = {
            "refresh_token": rtoken,
            "client_id": self.env["google.service"]._get_client_id("calendar"),
            "client_secret": ICP.get_param("google_calendar_client_secret"),
            "grant_type": "refresh_token",
        }
        headers = {"Content-type": "application/x-www-form-urlencoded"}
        dummy, response, dummy2 = self.env["google.service"]._do_request(
            GOOGLE_TOKEN_ENDPOINT, params=data, headers=headers, method="POST", preuri="")
        return (response or {}).get("access_token")

    # ------------------------------------------- google call (refresh on 401)
    def _amc_google_request(self, uri, method="GET", params=None):
        """Call Google; on a 401 refresh the token once and retry.

        Note: Odoo's google.service._do_request only forwards headers for
        POST/PATCH/PUT (not GET/DELETE), so the access token is passed as a
        query param for GET and as an Authorization header for POST."""
        self.ensure_one()
        last_err = None
        for force in (False, True):
            token = self._amc_access_token(force_refresh=force)
            try:
                if method == "GET":
                    query = dict(params or {})
                    query["access_token"] = token
                    dummy, content, dummy2 = self.env["google.service"]._do_request(
                        uri, query, {}, method="GET")
                else:
                    headers = {"Authorization": "Bearer %s" % token, "Content-type": "application/json"}
                    dummy, content, dummy2 = self.env["google.service"]._do_request(
                        uri, params, headers, method=method)
                return content
            except requests.HTTPError as err:
                last_err = err
                status = err.response.status_code if err.response is not None else None
                if status == 401 and not force:
                    continue  # refresh + retry once
                raise
        raise last_err

    # -------------------------------------------------------------- free/busy
    def _amc_provider_freebusy(self, calendar_ids, start_dt, end_dt):
        """Call Google Free/Busy. Returns {calendar_id: [(start_naive_utc, stop_naive_utc)]}."""
        self.ensure_one()
        if not calendar_ids:
            return {}
        body = json.dumps({
            "timeMin": pytz.utc.localize(start_dt).isoformat(),
            "timeMax": pytz.utc.localize(end_dt).isoformat(),
            "items": [{"id": cid} for cid in calendar_ids],
        })
        content = self._amc_google_request("/calendar/v3/freeBusy", method="POST", params=body)
        result = {}
        for cid, data in ((content or {}).get("calendars") or {}).items():
            result[cid] = [(self._amc_parse_dt(s["start"]), self._amc_parse_dt(s["end"]))
                           for s in (data.get("busy") or [])]
        return result

    @staticmethod
    def _amc_parse_dt(value):
        """ISO8601 (with Z or offset) -> naive UTC datetime."""
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.astimezone(pytz.utc).replace(tzinfo=None)

    def _amc_provider_list_calendars(self):
        """Return [{'id':..., 'summary':...}] of calendars visible to this account."""
        self.ensure_one()
        content = self._amc_google_request("/calendar/v3/users/me/calendarList", method="GET", params={})
        # summaryOverride is the user's custom name for the calendar; summary is the owner's title
        return [{"id": it["id"], "summary": it.get("summaryOverride") or it.get("summary") or it["id"]}
                for it in ((content or {}).get("items") or [])]

    # ------------------------------------------------------------------ cache
    def _amc_cache_ttl(self):
        return int(self.env["ir.config_parameter"].sudo().get_param(
            "hyc_appointment_multi_calendar.cache_ttl", 180))

    def _amc_busy(self, calendar_ids, start_dt, end_dt):
        """TTL-cached wrapper around _amc_provider_freebusy."""
        self.ensure_one()
        key = (self.id, tuple(sorted(calendar_ids)), start_dt, end_dt)
        cache = self.env.registry._amc_busy_cache
        now = time.monotonic()
        hit = cache.get(key)
        if hit and hit[0] > now:
            return hit[1]
        value = self._amc_provider_freebusy(calendar_ids, start_dt, end_dt)
        cache[key] = (now + self._amc_cache_ttl(), value)
        return value

    def _register_hook(self):
        super()._register_hook()
        if not hasattr(self.env.registry, "_amc_busy_cache"):
            self.env.registry._amc_busy_cache = {}

    # ------------------------------------------------------------ error flags
    def _amc_flag_error(self, message):
        self.sudo().write({"token_status": "error", "last_error": (message or "")[:500]})

    def _amc_clear_error(self):
        if self.token_status != "ok":
            self.sudo().write({"token_status": "ok", "last_error": False})
