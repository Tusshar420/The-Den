"""
Den health watchdog. Every `check_minutes` it checks, in plain terms:
  - the database opens and passes a quick check
  - free disk space is above `min_free_gb`
  - the newest backup is younger than `backup_max_hours` and opens cleanly (checked once a day)
  - no task has been "running" longer than `stuck_hours`
It emails one message when a problem appears and one when it clears (never repeats the same
problem). Only names of problems are sent - never task text or any work content.

Command (POST /modules/commands/health-check): runs the checks now and returns the result as JSON.
Email switch: event "den_health" (Settings > Email). A module: change it, then
POST /modules/den_health/reload - never a restart.
"""

import json
import shutil
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any

import db
import den_system
import email_templates
import mailer

EVENT = "den_health"

SPEC = {
    "kind": "warn",
    "subject": "Den health: {headline}",
    "headline": "{headline}",
    "lines": ["{detail}"],
}


def _quick_check(path, readonly=True) -> str:
    """'ok' or the problem. Opens its own connection so the Den's lock is not held."""
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
        try:
            row = conn.execute("PRAGMA quick_check").fetchone()
        finally:
            conn.close()
        return "ok" if row and row[0] == "ok" else f"integrity problem: {row[0] if row else 'no answer'}"
    except sqlite3.Error as e:
        return f"cannot open: {e}"


def run_checks(config: dict[str, Any], backups_checked_today: bool = False,
               now: datetime = None) -> dict[str, str]:
    """Returns {problem_key: plain sentence} - empty means all healthy."""
    now = now or datetime.now(timezone.utc)
    problems: dict[str, str] = {}

    result = _quick_check(db.DB_PATH)
    if result != "ok":
        problems["database"] = f"The Den's database has a problem ({result})."

    try:
        free_gb = shutil.disk_usage(db.DB_PATH.parent).free / 1e9
        if free_gb < float(config["min_free_gb"]):
            problems["disk"] = f"Only {free_gb:.1f} GB of disk space is left. Free some space soon."
    except OSError:
        pass

    try:
        backups = den_system.backup_list()
    except Exception:
        backups = []
    if not backups:
        problems["backup_missing"] = "There is no backup yet."
    else:
        newest = backups[0]
        age_h = (now - datetime.fromisoformat(newest["at"])).total_seconds() / 3600
        if age_h > float(config["backup_max_hours"]):
            problems["backup_old"] = f"The newest backup is {int(age_h)} hours old."
        elif not backups_checked_today:
            r = _quick_check(den_system.backup_dir() / newest["name"])
            if r != "ok":
                problems["backup_bad"] = f"The newest backup would not restore cleanly ({r})."

    limit = float(config["stuck_hours"]) * 3600
    stuck = 0
    for t in db.list_all_tasks(limit=1000, statuses=["running"]):
        try:
            started = datetime.fromisoformat(t.get("started_at") or "")
        except ValueError:
            continue
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        if (now - started).total_seconds() > limit:
            stuck += 1
    if stuck:
        problems["stuck"] = f"{stuck} task(s) have been running for more than {config['stuck_hours']} hours."
    return problems


class Module:
    def initialize(self, ctx):
        self.ctx = ctx
        email_templates.EVENTS[EVENT] = SPEC
        ctx.add_cleanup(lambda: email_templates.EVENTS.pop(EVENT, None))
        ctx.register_command("health-check", self._command, "Run the health checks now")

    def start(self):
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="den-health")
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=30)

    def _loop(self):
        interval = max(1, int(self.ctx.config["check_minutes"])) * 60
        while not self._stop.wait(interval):
            try:
                self.check()
            except Exception:
                self.ctx.log.exception("Health check failed")

    def _command(self, arg: str) -> str:
        problems = run_checks(self.ctx.config)
        return json.dumps({"healthy": not problems, "problems": problems})

    def check(self, now: datetime = None) -> dict[str, str]:
        now = now or datetime.now(timezone.utc)
        today = now.strftime("%Y-%m-%d")
        done_today = self.ctx.get_state("backup_checked", "") == today
        problems = run_checks(self.ctx.config, done_today, now)
        if not done_today:
            self.ctx.set_state("backup_checked", today)
        known = self.ctx.get_state("known", {})
        new = {k: v for k, v in problems.items() if k not in known}
        cleared = [k for k in known if k not in problems]
        self.ctx.set_state("known", problems)   # saved first, so a failed email never repeats
        if new:
            self._mail("Something needs attention", "\n".join(f"- {v}" for v in new.values()))
        if cleared and not problems:
            self._mail("All good again", "Everything that was reported has been fixed.")
        return problems

    def _mail(self, headline: str, detail: str):
        if mailer.enabled(EVENT) and mailer.configured() and not db.sleep_mode_active():
            mailer.send(EVENT, headline=headline, detail=detail)
