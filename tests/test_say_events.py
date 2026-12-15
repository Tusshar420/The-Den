"""What Claude says while it works is saved as it arrives, so the chat can show it at once."""

from tests.helpers import TestBase  # noqa: I001 - first, so the shell's real API keys are cleared

import db


class SayEvents(TestBase):
    def make(self):
        return db.add_task(self.project["id"], "hi", 0, None, lane="agent")

    def test_say_is_kept_in_full_and_leaves_the_live_line_alone(self):
        t = self.make()
        db.add_task_event(t["id"], "tool", "Reading a.py")
        db.add_task_event(t["id"], "say", "Still checking the last two test cases... " + "x" * 900)
        ev = db.list_task_events([t["id"]])[t["id"]]
        self.assertEqual([e["kind"] for e in ev], ["tool", "say"])
        self.assertGreater(len(ev[1]["text"]), 500)
        self.assertEqual(db.get_task(t["id"])["current_step"], "Reading a.py")

    def test_activity_feed_skips_say(self):
        t = self.make()
        db.add_task_event(t["id"], "say", "Working on it")
        db.add_task_event(t["id"], "tool", "Reading a.py")
        self.assertEqual([e["kind"] for e in db.list_recent_events(10)], ["tool"])
