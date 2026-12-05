"""Changing a running task's permission mode (worker.switch_mode): the CLI is stopped and run
again under the new mode. If Claude had not answered yet, its session may not hold the request,
so the request itself is sent again rather than a bare "carry on" (task #1881 lost its request
that way). A fake `claude` script stands in for Claude Code and logs what it was handed."""

import asyncio
import json
import stat
import textwrap
from pathlib import Path

from tests.helpers import TestBase

import db
import worker


class ModeSwitchTest(TestBase):
    def setUp(self):
        super().setUp()
        old = worker.CLAUDE_BIN
        self.addCleanup(setattr, worker, "CLAUDE_BIN", old)
        self.log = Path(self._tmp.name) / "calls.log"
        self.mark = Path(self._tmp.name) / "first-run-done"

    def fake_claude(self, first_run: str) -> None:
        # Each run logs its args and the message it was sent. The first run then does
        # `first_run` and waits to be stopped; later runs finish straight away.
        path = Path(self._tmp.name) / "claude"
        path.write_text("#!/bin/sh\n" + textwrap.dedent(f"""
            read line
            echo "$* | $line" >> {self.log}
            if [ ! -e {self.mark} ]; then
              touch {self.mark}
              {first_run}
              sleep 20
            fi
            echo '{{"type":"result","result":"done","session_id":"s2"}}'
        """))
        path.chmod(path.stat().st_mode | stat.S_IEXEC)
        worker.CLAUDE_BIN = str(path)

    def run_and_switch(self, session_id=None):
        task = db.add_task(self.project["id"], "add nested comments", 0)
        db.mark_running(task["id"])
        tid = task["id"]

        async def switch():
            while not self.log.exists():
                await asyncio.sleep(0.05)
            await asyncio.sleep(0.5)
            self.assertTrue(worker.switch_mode(tid, "auto"))

        async def both():
            res, _ = await asyncio.gather(
                worker.run_claude_task("add nested comments", self._tmp.name, tid, session_id), switch())
            return res
        res = asyncio.run(both())
        runs = self.log.read_text().strip().splitlines()
        sent = [json.loads(r.split(" | ", 1)[1])["message"]["content"] for r in runs]
        args = [r.split(" | ", 1)[0] for r in runs]
        return res, sent, args

    def test_switch_before_any_answer_sends_the_request_again(self):
        self.fake_claude("""echo '{"type":"system","subtype":"init","session_id":"s1"}'""")
        res, sent, args = self.run_and_switch()
        self.assertTrue(res.success)
        self.assertEqual(sent, ["add nested comments", "add nested comments"])
        self.assertNotIn("--resume", args[1], "a fresh task starts fresh again, not in the half-made session")

    def test_switch_before_any_answer_keeps_the_thread_session(self):
        self.fake_claude("""echo '{"type":"system","subtype":"init","session_id":"s1"}'""")
        _, sent, args = self.run_and_switch(session_id="thread-1")
        self.assertEqual(sent[1], "add nested comments")
        self.assertIn("--resume thread-1", args[1])

    def test_switch_after_an_answer_carries_on_in_the_same_session(self):
        self.fake_claude("""
              echo '{"type":"system","subtype":"init","session_id":"s1"}'
              echo '{"type":"assistant","session_id":"s1","message":{"content":[{"type":"text","text":"on it"}]}}'
        """)
        _, sent, args = self.run_and_switch()
        self.assertIn("Carry on exactly where you left off", sent[1])
        self.assertIn("--resume s1", args[1])
