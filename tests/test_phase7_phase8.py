"""
Unit and Integration Test Suite for Phase 7 & Phase 8
Covers tasks T134 - T140:
- T134: Optimistic concurrency control (OCC) versioning & If-Match headers for tracker cards.
- T135: Reminder delivery: `send_due` is tested on PostgreSQL in
  services/jaryan-api/tests/test_events_and_privacy.py.
- T136: Automated interview reminders (24h and 2h prior) in Persian and English.
- T137 to T140: the web app is tested in services/jaryan-web (unit tests and e2e).
"""

import os
import sys
import unittest
from datetime import timedelta

from jaryan_common.clock import utcnow

# Ensure UTF-8 output
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


class Phase7Phase8TestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Evict any other service's 'app' modules (e.g. jaryan-bot) from sys.modules
        for mod_name in list(sys.modules.keys()):
            if mod_name == "app" or mod_name.startswith("app."):
                del sys.modules[mod_name]

        # Set up python path for jaryan-api
        api_path = os.path.join(REPO_ROOT, "services", "jaryan-api")
        while api_path in sys.path:
            sys.path.remove(api_path)
        sys.path.insert(0, api_path)

        import app

        api_app_dir = os.path.join(api_path, "app")
        if hasattr(app, "__path__") and api_app_dir not in app.__path__:
            app.__path__.insert(0, api_app_dir)

        import app.handlers.tracker as tracker
        import app.services.reminders as reminders

        cls.reminders_mod = reminders
        cls.tracker_mod = tracker

    @classmethod
    def tearDownClass(cls):
        for mod_name in list(sys.modules.keys()):
            if mod_name == "app" or mod_name.startswith("app."):
                del sys.modules[mod_name]
        api_path = os.path.join(REPO_ROOT, "services", "jaryan-api")
        while api_path in sys.path:
            sys.path.remove(api_path)

    # -------------------------------------------------------------------------
    # T134: Optimistic Concurrency Control (OCC) Tests
    # -------------------------------------------------------------------------

    def test_t134_occ_version_mismatch_detection(self):
        """T134: A stale version, in the header or the body, is a 409 problem that names the current one"""
        from jaryan_common.errors import Problem

        card = self.tracker_mod.TrackerItem(version=2)
        for given in ({"if_match": '"1"'}, {"version": 1}, {"if_match": '"2"', "version": 1}):
            with self.assertRaises(Problem) as ctx:
                self.check(card, **given)
            self.assertEqual(ctx.exception.status, 409)
            self.assertEqual(ctx.exception.slug, "version-conflict")
            self.assertEqual(ctx.exception.extra["current_version"], 2)

    def test_t134_occ_matching_version_passes(self):
        """T134: The current version, or none at all, is accepted. The increment is tested through the API"""
        card = self.tracker_mod.TrackerItem(version=3)
        for given in ({}, {"if_match": '"3"'}, {"version": 3}, {"if_match": 'W/"3"', "version": 3}):
            self.check(card, **given)

    def check(self, card, if_match=None, version=None):
        self.tracker_mod.check_version(card, self.tracker_mod.expected_version(version, if_match))

    # -------------------------------------------------------------------------
    # T135 & T136: Reminders Scheduling & Background Worker Tests
    # -------------------------------------------------------------------------

    def test_t136_schedule_interview_reminders_24h_and_2h(self):
        """T136: Setting interview_at auto-schedules reminders at -24h and -2h in fa & en"""
        now = utcnow()
        expected = {"fa": ("۲۴ ساعت", "۲ ساعت", "دیجی‌کالا"), "en": ("24 hours", "2 hours", "Snapp")}
        for locale, (day, hours, company) in expected.items():
            card = self.tracker_mod.TrackerItem(
                title="Senior Python Backend", company_name=company, interview_at=now + timedelta(days=3)
            )
            first, second = self.reminders_mod.interview_reminders(card, locale, now)
            self.assertEqual(first.reminder_type, "interview_24h")
            self.assertEqual(first.scheduled_at, card.interview_at - timedelta(hours=24))
            self.assertIn(day, first.message)
            self.assertIn(company, first.message)
            self.assertEqual(second.reminder_type, "interview_2h")
            self.assertEqual(second.scheduled_at, card.interview_at - timedelta(hours=2))
            self.assertIn(hours, second.message)

    def test_t136_reminders_in_the_past_are_not_made(self):
        now = utcnow()
        card = self.tracker_mod.TrackerItem(title="x", company_name=None, interview_at=now + timedelta(hours=5))
        kinds = [r.reminder_type for r in self.reminders_mod.interview_reminders(card, "fa", now)]
        self.assertEqual(kinds, ["interview_2h"])


if __name__ == "__main__":
    unittest.main()
