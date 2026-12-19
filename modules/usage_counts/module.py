"""
Usage counts: how often each Den feature is used, sent to the central server on a schedule.

Only three things per feature ever exist here or leave this computer:
    feature    a name from ALLOWED below (anything else is dropped)
    uses       a running total since install (an integer)
    last_used  a UTC time, "YYYY-MM-DDTHH:MM:SSZ"
It never reads or sends work content: no chats, files, task text, project or client names, notes,
paths or seconds spent. The upload is built by `build_payload`, which constructs every row from
scratch out of those three fields, so nothing else can ride along (tests/test_usage_counts.py).

Where the counts come from (counts only, no content is looked at):
  * den_usage's table `den_usage_daily`: only the `section` and `opens` columns, summed. When a
    section's total goes up, that many uses are added and last_used is set to now. Its
    "__session__" row becomes the feature "app_open".
  * TASK_ADDED / TASK_COMPLETED events become "tasks" / "tasks_done". The event payload (which holds
    the task text) is ignored completely; only "it happened" is counted.
  * The command `usage-count {"feature": "crm"}` for the dashboard or another module.

Upload: `POST {server}/v1/usage` (docs/API_CONTRACT.md section 3) with this Den's licence token and
computer id, taken from den_license. No licence (e.g. the owner's own Den) = nothing is sent.

Config:
  interval_minutes  how often to upload (default 360 = 6 hours; kept between 15 and 10080)
  server_url        where to send; empty = the server written in this Den's licence.
                    HTTPS only (plain http is allowed to this computer, for testing).

Commands (POST /modules/commands/<name>, body {"arg": "<json>"}):
  usage-counts        exactly what would be sent (no token), server, schedule, last upload
  usage-counts-send   collect and upload now
  usage-count         {"feature": "<name>", "n"?: 1}  add uses to an allowed feature

State (ctx.get_state): "counts" {feature: {uses, last_used}}, "seen" {section: opens total},
"last_upload" {at, ok, code, reason, stored, rows}.

A module, so a change here needs POST /modules/usage_counts/reload, never a restart.
"""

import json
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urlparse

import db
from den_modules import events

# The only feature names that are ever counted or sent. The Den's sections (den_usage LABELS),
# plus what this module adds. Same names as server/features.py.
ALLOWED = frozenset({
    "home", "projects", "clients", "contacts", "team", "crm", "crmx", "recipes", "review",
    "activity", "email", "notes", "connections", "devices", "briefing", "calendar", "usage",
    "accounts", "providers", "routing", "voice", "settings", "bin", "messages", "about", "setup",
    "guides", "updates", "analytics", "inbox", "todo",
    "app_open", "tasks", "tasks_done",
})
SESSION_SECTION = "__session__"     # den_usage's row for "the Den was opened"
FEATURE_RE = re.compile(r"^[a-z0-9][a-z0-9_:-]{0,59}$")     # the server's rule, checked as well
TIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
MAX_USES = 10_000_000
MAX_ROWS = 200
MAX_REPLY = 64 * 1024
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}

FIRST_DELAY = 120                   # seconds after start before the first collect/upload
COLLECT_SECONDS = 600               # how often den_usage's totals are read
RETRY_SECONDS = 600                 # after a failed upload, try again this soon (checked every COLLECT_SECONDS)
MIN_INTERVAL, MAX_INTERVAL, DEFAULT_INTERVAL = 15, 7 * 24 * 60, 360


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def allowed(feature: Any) -> bool:
    return isinstance(feature, str) and feature in ALLOWED and bool(FEATURE_RE.match(feature))


def _uses(v: Any) -> Optional[int]:
    if isinstance(v, bool) or not isinstance(v, int):
        return None
    return max(0, min(v, MAX_USES))


def _time(v: Any) -> Optional[str]:
    return v if isinstance(v, str) and TIME_RE.match(v) else None


def clean_rows(counts: Any) -> list[dict[str, Any]]:
    """The rows that may be sent: allowed feature names only, and each row rebuilt with exactly
    feature / uses / last_used. Anything else in the input is never copied."""
    rows: list[dict[str, Any]] = []
    if not isinstance(counts, dict):
        return rows
    for feature in sorted(counts):
        entry = counts[feature]
        if not allowed(feature) or not isinstance(entry, dict):
            continue
        uses, last = _uses(entry.get("uses")), _time(entry.get("last_used"))
        if uses is None or last is None:
            continue
        rows.append({"feature": feature, "uses": uses, "last_used": last})
    return rows[:MAX_ROWS]


def build_payload(token: str, machine: str, counts: Any) -> dict[str, Any]:
    """The whole upload body. Three top-level keys, three keys per row, nothing else, ever."""
    return {"token": str(token), "machine": str(machine)[:64], "counts": clean_rows(counts)}


def check_url(url: Any) -> Optional[str]:
    """The server address, tidied, or None if it isn't safe: HTTPS, or http to this computer."""
    url = (url if isinstance(url, str) else "").strip().rstrip("/")
    try:
        p = urlparse(url)
    except ValueError:
        return None
    if not p.hostname or p.username or p.password or p.query or p.fragment:
        return None
    if p.scheme == "https" or (p.scheme == "http" and p.hostname in LOCAL_HOSTS):
        return url
    return None


def _arg(text: str) -> dict[str, Any]:
    if not (text or "").strip():
        return {}
    try:
        v = json.loads(text)
    except ValueError:
        return {}
    return v if isinstance(v, dict) else {}


class Module:
    def initialize(self, ctx):
        self.ctx = ctx
        self._lock = threading.RLock()
        self._sending = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        ctx.subscribe(events.TASK_ADDED, lambda _payload: self.bump("tasks"))        # payload never read
        ctx.subscribe(events.TASK_COMPLETED, lambda _payload: self.bump("tasks_done"))
        ctx.register_command("usage-counts", self.report, "Usage counts: exactly what would be sent, and when")
        ctx.register_command("usage-counts-send", self.send_now, "Usage counts: collect and upload now")
        ctx.register_command("usage-count", self.count_command, "Usage counts: add a use to an allowed feature")

    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="den-usage-counts")
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=30)
            self._thread = None

    # ------------------------------------------------------------ settings
    def interval_seconds(self) -> int:
        try:
            minutes = int(self.ctx.config.get("interval_minutes", DEFAULT_INTERVAL))
        except (TypeError, ValueError):
            minutes = DEFAULT_INTERVAL
        return max(MIN_INTERVAL, min(minutes, MAX_INTERVAL)) * 60

    def _licence(self) -> dict[str, Any]:
        """{"token", "machine", "server_url"} from den_license, or {} when this Den has no licence."""
        dep = self.ctx.dependency("den_license")
        if dep is None:
            return {}
        try:
            st = dep.client.get("license", {}) or {}
            token = st.get("token") if isinstance(st, dict) else None
            if not token:
                return {}
            return {"token": str(token), "machine": str(dep.info("").get("machine_id") or ""),
                    "server_url": str(st.get("server_url") or "")}
        except Exception as e:   # noqa: BLE001 - a licence problem must never break counting
            self.ctx.log.info("licence not readable: %s", type(e).__name__)
            return {}

    def server_url(self, lic: Optional[dict[str, Any]] = None) -> Optional[str]:
        configured = (self.ctx.config.get("server_url") or "").strip()
        if configured:
            return check_url(configured)
        return check_url((lic if lic is not None else self._licence()).get("server_url", ""))

    # ------------------------------------------------------------ counting
    def _counts(self) -> dict[str, Any]:
        c = self.ctx.get_state("counts", {})
        return dict(c) if isinstance(c, dict) else {}

    def bump(self, feature: str, n: int = 1, when: Optional[str] = None) -> bool:
        """Add n uses to an allowed feature. Unknown names are dropped (returns False)."""
        if not allowed(feature) or _uses(n) is None or n <= 0:
            return False
        with self._lock:
            counts = self._counts()
            old = counts.get(feature) if isinstance(counts.get(feature), dict) else {}
            uses = (_uses(old.get("uses")) or 0) + n
            counts[feature] = {"uses": min(uses, MAX_USES), "last_used": when or now_iso()}
            self.ctx.set_state("counts", counts)
        return True

    def count_command(self, arg_text: str = "") -> dict[str, Any]:
        a = _arg(arg_text)
        feature, n = a.get("feature"), a.get("n", 1)
        if _uses(n) is None or not 1 <= n <= 1000:
            return {"ok": False, "reason": "bad_count"}
        if not self.bump(feature, n):
            return {"ok": False, "reason": "not_allowed"}
        return {"ok": True, "feature": feature}

    def _section_totals(self) -> dict[str, int]:
        """den_usage's running opens per section. Only the section name and the opens number are read."""
        with db._lock:
            conn = db.get_conn()
            exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='den_usage_daily'").fetchone()
            if not exists:
                return {}
            rows = conn.execute("SELECT section, SUM(opens) AS opens FROM den_usage_daily GROUP BY section").fetchall()
        return {r["section"]: int(r["opens"] or 0) for r in rows}

    def collect(self) -> int:
        """Turn growth in den_usage's totals into uses. Returns how many uses were added."""
        totals = self._section_totals()
        added = 0
        with self._lock:
            seen = self.ctx.get_state("seen", {})
            seen = dict(seen) if isinstance(seen, dict) else {}
            stamp = now_iso()
            for section, total in totals.items():
                feature = "app_open" if section == SESSION_SECTION else section
                before = seen.get(section, 0) if isinstance(seen.get(section), int) else 0
                seen[section] = total
                if not allowed(feature) or total <= before:
                    continue          # a lower total means den_usage's table was reset: just re-base
                if self.bump(feature, total - before, stamp):
                    added += total - before
            self.ctx.set_state("seen", seen)
        return added

    # ------------------------------------------------------------ upload
    def upload(self) -> dict[str, Any]:
        """Send the counts. Never raises; the outcome is kept in state "last_upload"."""
        if not self._sending.acquire(blocking=False):
            return {"ok": False, "reason": "busy"}
        try:
            result = self._upload()
        finally:
            self._sending.release()
        result["at"] = now_iso()
        self.ctx.set_state("last_upload", result)
        return result

    def _upload(self) -> dict[str, Any]:
        lic = self._licence()
        if not lic.get("token") or not lic.get("machine"):
            return {"ok": False, "code": 0, "reason": "no_licence"}
        url = self.server_url(lic)
        if not url:
            return {"ok": False, "code": 0, "reason": "no_server"}
        with self._lock:
            payload = build_payload(lic["token"], lic["machine"], self._counts())
        code, body = self._post(url + "/v1/usage", payload)
        rows = len(payload["counts"])
        if code == 200 and body.get("ok") is True:
            stored = body.get("stored") if isinstance(body.get("stored"), int) else rows
            self.ctx.log.info("usage counts sent (%d rows)", rows)
            return {"ok": True, "code": 200, "reason": "", "stored": stored, "rows": rows}
        reason = body.get("reason") if isinstance(body.get("reason"), str) else ("offline" if code == 0 else "server_error")
        self.ctx.log.warning("usage counts not sent (will retry in %d min): %s %s", RETRY_SECONDS // 60, code, reason[:40])
        return {"ok": False, "code": code, "reason": reason[:40], "rows": rows}

    def _post(self, url: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """(HTTP code, JSON body). Code 0 = no answer."""
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": "TheDen-usage"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, self._json(r.read(MAX_REPLY))
        except urllib.error.HTTPError as e:
            try:
                raw = e.read(MAX_REPLY)
            except Exception:   # noqa: BLE001
                raw = b""
            return e.code, self._json(raw)
        except (urllib.error.URLError, socket.timeout, TimeoutError, OSError, ValueError) as e:
            self.ctx.log.info("usage server not reachable (%s)", type(e).__name__)
            return 0, {}

    @staticmethod
    def _json(raw: bytes) -> dict[str, Any]:
        try:
            v = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {}
        return v if isinstance(v, dict) else {}

    # ------------------------------------------------------------ schedule
    def _due(self, now: Optional[float] = None) -> bool:
        last = self.ctx.get_state("last_upload", {})
        at = last.get("at") if isinstance(last, dict) else None
        if not at:
            return True
        try:
            then = datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            return True
        # A failed upload (offline, server down) is tried again soon, not after a whole interval.
        wait = self.interval_seconds()
        if isinstance(last, dict) and last.get("ok") is False:
            wait = min(wait, RETRY_SECONDS)
        return (now or time.time()) - then >= wait

    def tick(self) -> Optional[dict[str, Any]]:
        self.collect()
        return self.upload() if self._due() else None

    def _loop(self):
        if self._stop.wait(FIRST_DELAY):
            return
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:
                self.ctx.log.exception("usage counts tick failed")
            if self._stop.wait(min(COLLECT_SECONDS, self.interval_seconds())):
                return

    # ------------------------------------------------------------ commands
    def report(self, _arg_text: str = "") -> dict[str, Any]:
        try:
            self.collect()
        except Exception as e:   # noqa: BLE001
            self.ctx.log.info("collect: %s", type(e).__name__)
        lic = self._licence()
        last = self.ctx.get_state("last_upload", None)
        return {"counts": clean_rows(self._counts()), "allowed": sorted(ALLOWED),
                "server_url": self.server_url(lic), "has_licence": bool(lic.get("token")),
                "interval_minutes": self.interval_seconds() // 60,
                "last_upload": last if isinstance(last, dict) else None}

    def send_now(self, _arg_text: str = "") -> dict[str, Any]:
        self.collect()
        return self.upload()
