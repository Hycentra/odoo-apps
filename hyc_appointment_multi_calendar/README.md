# Multi-Calendar Availability for Appointments (`hyc_appointment_multi_calendar`)

Make Odoo 19 Appointments honor a staff user's **extra** Google calendars (not just the
primary) when generating bookable slots, configured **per appointment type**, via
read-only Google Free/Busy.

## What it does

Odoo's Appointment app only checks the staff user's primary Google calendar. This module
lets each appointment type select additional calendars whose busy times block its slots.
No two-way sync, no events copied, upgrade-safe.

## Configure

1. On the appointment type, connect Google (Odoo's built-in "Connect Google").
2. Open the **Availability Calendars** tab.
3. Click **Refresh calendars from Google**, then toggle **Block slots** on the calendars
   that should remove conflicting slots.

System parameters:
- `hyc_appointment_multi_calendar.cache_ttl` (default `180`) — Free/Busy cache seconds.
- `hyc_appointment_multi_calendar.fail_closed` (default `False`) — block unverifiable
  slots instead of failing open.

## Technical

- Extends `appointment.type._slot_availability_prepare_users_values` (batch Free/Busy
  fetch) and `_slot_availability_is_user_available` (block overlapping slots).
- Models: `appointment.calendar.account` (Google connection, reuses
  `res.users._get_google_calendar_token()`), `appointment.external.calendar` (per-type
  calendar rows).
- Fail-open with account error flagging.

## Roadmap

- Microsoft / Outlook provider (Graph `getSchedule`).
- Optionally surface external events inside the Odoo calendar grid.

License: OPL-1. Author: Hycentra (https://www.hycentra.com).
