"""
Unit and Integration Test Suite for Phase 5 & Phase 6
- T130: Telegram & Bale webhook receivers and command routing
- T131: Persian/English NLU parameter extraction (city, salary, skills, remote)

These work on real rows and a stand-in for Core, so they live with the code they test:
- T127, T129 (matching, quiet hours, hourly cap, one message per person and job) and
  T128 (delivery through Core, and what happens when it is down): services/jaryan-alerts/tests/test_alerts.py
- T132 (ownership of a source): services/jaryan-sources/tests/test_claims_and_staff.py
- T133 (opt-out closes the jobs and announces it): services/jaryan-sources/tests/test_sources.py
The whole path from a posting to a notification: tests/test_end_to_end.py
"""

import importlib.util
import os
import sys
import unittest

# Ensure UTF-8 output
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def load_module_from_file(module_name: str, rel_path: str):
    abs_path = os.path.join(REPO_ROOT, rel_path)
    spec = importlib.util.spec_from_file_location(module_name, abs_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


class Phase5Phase6TestCase(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        # Load Phase 6 modules
        for mod_name in list(sys.modules.keys()):
            if mod_name == "app" or mod_name.startswith("app."):
                del sys.modules[mod_name]

        # Ensure jaryan-bot is in sys.path for internal relative/absolute imports
        bot_path = os.path.join(REPO_ROOT, "services", "jaryan-bot")
        while bot_path in sys.path:
            sys.path.remove(bot_path)
        sys.path.insert(0, bot_path)

        import app

        bot_app_dir = os.path.join(bot_path, "app")
        if hasattr(app, "__path__") and bot_app_dir not in app.__path__:
            app.__path__.insert(0, bot_app_dir)

        cls.bot_nlu_mod = load_module_from_file("jaryan_bot_nlu", "services/jaryan-bot/app/nlu/parser.py")
        cls.bot_webhook_mod = load_module_from_file("jaryan_bot_webhook", "services/jaryan-bot/app/handlers/webhook.py")
        cls.bot_commands_mod = load_module_from_file(
            "jaryan_bot_commands", "services/jaryan-bot/app/handlers/commands.py"
        )

    @classmethod
    def tearDownClass(cls):
        for mod_name in list(sys.modules.keys()):
            if mod_name == "app" or mod_name.startswith("app."):
                del sys.modules[mod_name]
        bot_path = os.path.join(REPO_ROOT, "services", "jaryan-bot")
        while bot_path in sys.path:
            sys.path.remove(bot_path)

    # -------------------------------------------------------------------------
    # T130: Telegram & Bale Webhook Receivers & Command Routing
    # -------------------------------------------------------------------------
    async def test_t130_webhook_receivers(self):
        """Test Telegram and Bale webhook payload normalization and event creation"""
        WebhookReceiver = self.bot_webhook_mod.WebhookReceiver
        Platform = self.bot_webhook_mod.Platform
        LocalizedMessages = self.bot_commands_mod.LocalizedMessages

        receiver = WebhookReceiver()
        messages = LocalizedMessages()

        # Test Telegram webhook
        telegram_payload = {
            "update_id": 999123,
            "message": {
                "message_id": 42,
                "from": {"id": 100200, "first_name": "Farhad"},
                "chat": {"id": 100200, "type": "private"},
                "date": 1729000000,
                "text": "/search پایتون در مشهد",
            },
        }
        tg_event = await receiver.receive_webhook(Platform.TELEGRAM, telegram_payload)
        self.assertIsNotNone(tg_event)
        self.assertEqual(tg_event.platform, Platform.TELEGRAM)
        self.assertEqual(tg_event.command, "/search")
        self.assertEqual(tg_event.event_type, "telegram./search")
        self.assertEqual(tg_event.chat_id, "100200")

        # Test localized response dispatch
        resp = messages.get_response("search", "fa", {"query": tg_event.text})
        self.assertIsNotNone(resp)
        self.assertIn("جست‌وجو", resp.text)

        # Test Bale webhook
        bale_payload = {
            "message": {
                "message_id": 88,
                "from": {"id": 300400},
                "chat": {"id": 300400},
                "date": "2026-10-15T12:00:00Z",
                "text": "/help",
            }
        }
        bale_event = await receiver.receive_webhook(Platform.BALE, bale_payload)
        self.assertIsNotNone(bale_event)
        self.assertEqual(bale_event.platform, Platform.BALE)
        self.assertEqual(bale_event.command, "/help")
        self.assertEqual(bale_event.event_type, "bale./help")

        resp_bale = messages.get_response("help", "fa")
        self.assertIn("راهنما", resp_bale.text)

    # -------------------------------------------------------------------------
    # T131: Enhanced NLU Parser for Structured Alert Parameters
    # -------------------------------------------------------------------------
    async def test_t131_nlu_structured_alert_parameter_extraction(self):
        """Test NLU parser extracts city, salary (with Persian numerals), skills, and remote status"""
        NLUParser = self.bot_nlu_mod.NLUParser
        parser = NLUParser()

        # Input 1: Persian alert with city, salary in millions, and skill
        parsed1 = parser.parse("/alert پایتون در تهران با حقوق حداقل 40 میلیون")
        self.assertIsNotNone(parsed1)
        self.assertEqual(parsed1.command, "alert")
        self.assertEqual(parsed1.parameters.get("location_city"), "تهران")
        self.assertEqual(parsed1.parameters.get("salary_min"), 40_000_000)
        self.assertIn("python", parsed1.parameters.get("skills", []))

        # Input 2: Persian alert with Persian numbers, remote, and different city
        parsed2 = parser.parse("هشدار ری‌اکت در اصفهان دورکاری حداقل ۳۵ میلیون تومان")
        self.assertIsNotNone(parsed2)
        self.assertEqual(parsed2.command, "alert")
        self.assertEqual(parsed2.parameters.get("location_city"), "اصفهان")
        self.assertEqual(parsed2.parameters.get("salary_min"), 35_000_000)
        self.assertIn("react", parsed2.parameters.get("skills", []))
        self.assertTrue(parsed2.parameters.get("is_remote"))

        # Input 3: English alert
        parsed3 = parser.parse("alert python and react developer in Tehran minimum 45000000")
        self.assertIsNotNone(parsed3)
        self.assertEqual(parsed3.command, "alert")
        self.assertEqual(parsed3.parameters.get("location_city"), "Tehran")
        self.assertEqual(parsed3.parameters.get("salary_min"), 45_000_000)
        self.assertTrue(any(s in parsed3.parameters.get("skills", []) for s in ("python", "react")))


if __name__ == "__main__":
    unittest.main()
