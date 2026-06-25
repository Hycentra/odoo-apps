{
    "name": "Multi-Calendar Availability",
    "version": "19.0.1.0.0",
    "category": "Productivity/Calendar",
    "summary": "Block Appointment slots with extra Google calendars, per appointment type.",
    "description": """
Odoo Appointments only check the staff user's primary Google calendar, so meetings on
other calendars (extra Google accounts, shared client calendars, subscribed Outlook
calendars) don't stop double-bookings. This module lets each appointment type pick the
extra calendars whose busy times should block its slots, via read-only Google Free/Busy.
No two-way sync, no events copied, upgrade-safe.
""",
    "author": "Hycentra",
    "maintainer": "Hycentra",
    "website": "https://www.hycentra.com",
    "support": "james.lui@hycentra.com",
    "license": "LGPL-3",
    "depends": ["appointment", "google_calendar"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_config_parameter.xml",
        "views/appointment_type_views.xml",
    ],
    "images": [
        "static/description/banner.png",
        "static/description/screenshot_availability_calendars.png",
    ],
    "installable": True,
    "application": False,
}
