"""modules/error_log: records errors (grouped), queues one fixer task at a time, follows its result,
and tells the owner when the error is big."""

import importlib.util
import logging
from unittest import mock

import db
import email_templates
from tests.helpers import ROOT, TestBase

_spec = importlib.util.spec_from_file_location("error_log_module", ROOT / "modules/error_log/module.py")
errlog = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(errlog)


class FakeCtx:
    def __init__(self):
        self.config, self.state, self.cleanups = {"auto_fix": True, "max_fixes_per_hour": 3}, {}, []
        self.log = logging.getLogger("test.error_log")

    def get_state(self, key, default=None):
        return self.state.get(key, default)

    def set_state(self, key, value):
        self.state[key] = value

    def add_cleanup(self, fn):
        self.cleanups.append(fn)

    def register_command(self, *a, **k):
        pass


class ErrorLog(TestBase):
    def setUp(self):
        super().setUp()
        self.ctx = FakeCtx()
        self.mod = errlog.Module()
        self.mod.initialize(self.ctx)
        self.addCleanup(lambda: [fn() for fn in reversed(self.ctx.cleanups)])
        self.mod.file = self.mod.root / "error_log_test.json"
        self.mod._project_id = lambda: self.project["id"]

    def boom(self, n=1):
        for i in range(n):
            try:
                raise ValueError(f"bad row {i}")
            except ValueError:
                logging.getLogger("the-den.test").exception("Thing failed for %s", 100 + i)
        self.mod._drain()

    def test_same_error_is_one_entry_with_a_count(self):
        self.boom(3)
        self.assertEqual(len(self.mod.entries), 1)
        e = next(iter(self.mod.entries.values()))
        self.assertEqual((e["count"], e["status"]), (3, "new"))
        self.assertIn("ValueError", e["trace"])

    def test_own_lines_are_not_recorded(self):
        logging.getLogger("the-den.module.error_log").error("mine")
        self.mod._drain()
        self.assertEqual(self.mod.entries, {})

    def test_fixer_is_queued_once_and_followed_to_fixed(self):
        self.boom()
        self.mod._start_fixes()
        e = next(iter(self.mod.entries.values()))
        self.assertEqual(e["status"], "investigating")
        self.mod._start_fixes()                       # one at a time: nothing more queued
        self.assertEqual(len(db.list_tasks(self.project["id"])), 1)
        db.mark_running(e["task_id"])
        db.mark_done(e["task_id"], "Checked.\nERROR_LOG_RESULT: FIXED | A bad row was skipped.")
        self.mod._follow_tasks()
        self.assertEqual((e["status"], e["summary"]), ("fixed", "A bad row was skipped."))

    def test_big_error_goes_to_the_owner_by_email(self):
        self.boom()
        self.mod._start_fixes()
        e = next(iter(self.mod.entries.values()))
        db.mark_running(e["task_id"])
        db.mark_done(e["task_id"], "ERROR_LOG_RESULT: NEEDS_OWNER | The database layout has to change.")
        with mock.patch.object(errlog.mailer, "send") as send:
            self.mod._follow_tasks()
        self.assertEqual(e["status"], "needs_owner")
        self.assertEqual(send.call_args.args[0], "error_needs_owner")

    def test_error_that_comes_back_after_a_fix_is_retried_then_handed_over(self):
        self.boom()
        e = next(iter(self.mod.entries.values()))
        e.update(status="fixed", fixed_at="2000-01-01T00:00:00+00:00", attempts=2)
        self.boom()
        self.assertEqual(e["status"], "new")
        with mock.patch.object(errlog.mailer, "send"), mock.patch("worker.notify_phone"):
            self.mod._start_fixes()
        self.assertEqual(e["status"], "needs_owner")

    def test_event_is_removed_on_stop(self):
        self.assertIn("error_needs_owner", email_templates.EVENTS)
        for fn in reversed(self.ctx.cleanups):
            fn()
        self.assertNotIn("error_needs_owner", email_templates.EVENTS)
