"""
modules/usage_counts: counts per feature (name, uses, last-used time) sent to the central server.

The hard rule under test: no work content can ever be part of the upload. Content is planted
everywhere it could come from (the task event payload, den_usage's table, the module's own state,
the count command) and the bytes that would go over the network are checked.

Loads the module with a fake ctx (like tests/test_approval_reminder.py) against the throwaway
database from tests/helpers.
"""

import importlib.util
import json
import time
import logging
import re
from unittest import mock

import db
from tests.helpers import ROOT, TestBase
from modules.den_usage.module import Module as DenUsage

_spec = importlib.util.spec_from_file_location("usage_counts_module", ROOT / "modules/usage_counts/module.py")
uc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(uc)

SECRETS = ["Top secret merger plan", "acme-client-confidential", "/Users/priya/Documents/salaries.xlsx",
           "chat: please draft the layoff email", "hunter2"]
ROW_KEYS = {"feature", "uses", "last_used"}
TOP_KEYS = {"token", "machine", "counts"}


class FakeLicence:
    """Stands in for den_license: a stored licence and the computer id."""
    def __init__(self, token="TOKEN123", server_url="https://central.example.com"):
        st = {"license": {"token": token, "public_key": "pk", "server_url": server_url}} if token else {}
        self.client = mock.Mock()
        self.client.get = lambda k, d=None: st.get(k, d)

    def info(self, _a=""):
        return {"kind": "install", "machine_id": "a" * 32}


class FakeCtx:
    def __init__(self, config=None, licence=None):
        self.config = {"interval_minutes": 360, "server_url": "", **(config or {})}
        self.state, self.commands, self.handlers = {}, {}, {}
        self.licence = licence
        self.log = logging.getLogger("test.usage_counts")

    def get_state(self, key, default=None):
        return json.loads(json.dumps(self.state[key])) if key in self.state else default

    def set_state(self, key, value):
        self.state[key] = json.loads(json.dumps(value))

    def register_command(self, name, fn, desc=""):
        self.commands[name] = fn

    def subscribe(self, event, fn):
        self.handlers[event] = fn

    def dependency(self, name):
        return self.licence if name == "den_license" else None


class Reply:
    def __init__(self, body, status=200):
        self.status, self._body = status, json.dumps(body).encode()

    def read(self, _n=None):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class UsageCounts(TestBase):
    def setUp(self):
        super().setUp()
        self.ctx = FakeCtx(licence=FakeLicence())
        self.mod = uc.Module()
        self.mod.initialize(self.ctx)
        self.den_usage = DenUsage()
        self.den_usage.initialize(mock.Mock())   # makes den_usage_daily

    def capture_upload(self, reply=None):
        """Run an upload and return (result, the exact bytes sent, the URL)."""
        sent = {}

        def fake_urlopen(req, timeout=None):
            sent["data"], sent["url"] = req.data, req.full_url
            return Reply(reply or {"ok": True, "stored": 1})

        with mock.patch.object(uc.urllib.request, "urlopen", side_effect=fake_urlopen):
            result = self.mod.send_now()
        return result, sent.get("data"), sent.get("url")

    # ---------------------------------------------------------------- the hard rule
    def test_build_payload_can_only_hold_name_uses_and_time(self):
        poisoned = {
            "projects": {"uses": 3, "last_used": "2026-11-20T09:14:00Z",
                         "prompt": SECRETS[0], "text": SECRETS[1], "file": SECRETS[2], "chat": SECRETS[3]},
            SECRETS[1]: {"uses": 1, "last_used": "2026-11-20T09:14:00Z"},          # content as a feature name
            "projects: " + SECRETS[0]: {"uses": 1, "last_used": "2026-11-20T09:14:00Z"},
            "crm": {"uses": SECRETS[4], "last_used": "2026-11-20T09:14:00Z"},       # content as a number
            "notes": {"uses": 2, "last_used": SECRETS[0]},                          # content as a time
            "email": {"uses": True, "last_used": "2026-11-20T09:14:00Z"},           # bool is not a count
            "task_text": {"uses": 1, "last_used": "2026-11-20T09:14:00Z"},          # well-formed but not allowed
        }
        payload = uc.build_payload("TOK", "m" * 32, poisoned)
        self.assertEqual(set(payload), TOP_KEYS)
        self.assertEqual(payload["counts"], [{"feature": "projects", "uses": 3, "last_used": "2026-11-20T09:14:00Z"}])
        for row in payload["counts"]:
            self.assertEqual(set(row), ROW_KEYS)
        blob = json.dumps(payload)
        for s in SECRETS:
            self.assertNotIn(s, blob)

    def test_no_content_reaches_the_network(self):
        # 1. a task with its full text arrives through the event
        task = {"id": 7, "prompt": SECRETS[0], "title": SECRETS[3], "project_id": 1, "result_summary": SECRETS[1]}
        self.ctx.handlers[uc.events.TASK_ADDED](task)
        self.ctx.handlers[uc.events.TASK_COMPLETED]({"task_id": 7, "result_summary": SECRETS[1]})
        # 2. den_usage got real sections and content-like section names
        self.den_usage.track(json.dumps({"new_session": True, "events": [
            {"section": "projects", "opens": 2, "seconds": 30},
            {"section": "acme-client-confidential", "opens": 5, "seconds": 9}]}))
        # 3. the count command is asked to count content
        self.assertFalse(self.mod.count_command(json.dumps({"feature": SECRETS[0]}))["ok"])
        self.assertFalse(self.mod.count_command(json.dumps({"feature": "salaries_xlsx"}))["ok"])
        # 4. the stored state itself is tampered with
        self.mod.collect()
        counts = self.ctx.get_state("counts")
        counts["projects"]["note"] = SECRETS[2]
        counts["hunter2"] = {"uses": 1, "last_used": "2026-11-20T09:14:00Z"}
        self.ctx.set_state("counts", counts)

        result, data, url = self.capture_upload()
        self.assertTrue(result["ok"], result)
        self.assertEqual(url, "https://central.example.com/v1/usage")
        text = data.decode()
        for s in SECRETS:
            self.assertNotIn(s, text)
        body = json.loads(text)
        self.assertEqual(set(body), TOP_KEYS)
        self.assertEqual(body["token"], "TOKEN123")
        self.assertEqual(body["machine"], "a" * 32)
        got = {r["feature"]: r["uses"] for r in body["counts"]}
        self.assertEqual(got, {"tasks": 1, "tasks_done": 1, "projects": 2, "app_open": 1})
        for row in body["counts"]:
            self.assertEqual(set(row), ROW_KEYS)
            self.assertIn(row["feature"], uc.ALLOWED)
            self.assertIsInstance(row["uses"], int)
            self.assertRegex(row["last_used"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    def test_every_allowed_name_passes_the_server_rule(self):
        server_rule = re.compile(r"^[a-z0-9][a-z0-9_:-]{0,59}$")
        for name in uc.ALLOWED:
            self.assertRegex(name, server_rule)

    # ---------------------------------------------------------------- counting
    def test_collect_adds_only_growth(self):
        track = lambda n: self.den_usage.track(json.dumps({"events": [{"section": "crm", "opens": n, "seconds": 1}]}))
        track(3)
        self.assertEqual(self.mod.collect(), 3)
        self.assertEqual(self.mod.collect(), 0)      # nothing new
        track(2)
        self.assertEqual(self.mod.collect(), 2)
        self.assertEqual(self.ctx.get_state("counts")["crm"]["uses"], 5)

    def test_count_command(self):
        self.assertTrue(self.mod.count_command(json.dumps({"feature": "calendar", "n": 2}))["ok"])
        self.assertEqual(self.ctx.get_state("counts")["calendar"]["uses"], 2)
        self.assertEqual(self.mod.count_command(json.dumps({"feature": "calendar", "n": True}))["reason"], "bad_count")
        self.assertEqual(self.mod.count_command(json.dumps({"feature": "calendar", "n": -1}))["reason"], "bad_count")

    # ---------------------------------------------------------------- upload rules
    def test_no_licence_sends_nothing(self):
        self.ctx.licence = FakeLicence(token=None)
        with mock.patch.object(uc.urllib.request, "urlopen") as urlopen:
            result = self.mod.send_now()
        urlopen.assert_not_called()
        self.assertEqual(result["reason"], "no_licence")

    def test_server_url_config_and_safety(self):
        self.ctx.config["server_url"] = "https://other.example.com/"
        self.assertEqual(self.capture_upload()[2], "https://other.example.com/v1/usage")
        self.ctx.config["server_url"] = "http://evil.example.com"
        with mock.patch.object(uc.urllib.request, "urlopen") as urlopen:
            self.assertEqual(self.mod.send_now()["reason"], "no_server")
        urlopen.assert_not_called()
        self.assertEqual(uc.check_url("http://127.0.0.1:8800"), "http://127.0.0.1:8800")
        self.assertIsNone(uc.check_url("https://user:pw@x.com"))

    def test_server_refusal_is_recorded(self):
        result, _, _ = self.capture_upload(reply={"ok": False, "reason": "revoked"})
        self.assertFalse(result["ok"])
        self.assertEqual(self.ctx.get_state("last_upload")["reason"], "revoked")

    def test_interval_schedule(self):
        self.assertTrue(self.mod._due())
        self.capture_upload()
        self.assertFalse(self.mod._due())
        self.ctx.config["interval_minutes"] = 1          # clamped up to 15 minutes
        self.assertEqual(self.mod.interval_seconds(), 15 * 60)

    def test_failed_upload_is_retried_soon_not_after_a_whole_interval(self):
        self.capture_upload(reply={"ok": False, "reason": "revoked"})
        self.assertFalse(self.mod._due())
        self.assertTrue(self.mod._due(time.time() + uc.RETRY_SECONDS + 5))      # soon again ...
        self.assertLess(uc.RETRY_SECONDS, self.mod.interval_seconds())          # ... well before a full interval

    def test_thread_starts_and_stops(self):
        with mock.patch.object(uc, "FIRST_DELAY", 3600):
            self.mod.start()
            self.assertTrue(self.mod._thread.is_alive())
            t = self.mod._thread
            self.mod.stop()
        self.assertFalse(t.is_alive())
