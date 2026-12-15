"""Colleague side: keep this Den's modules in line with what the owner allows for this person.

The owner picks the allowed modules in the Colleagues page. The choice reaches this Den with the
licence check-in (den_license keeps it as `modules`: "*" for everything, or a list of names).
This module then switches the others off, and switches them on again if the owner allows them later.

- Does nothing on the owner's own Den, or while there is no working licence.
- Never touches the modules this Den needs to stay licensed and updated (PROTECTED).
- Remembers which modules IT switched off (state "disabled"), and only ever switches those back on.
  A module the person switched off themselves is left alone.

Commands (POST /modules/commands/<name>):
  access-state   what the owner allows and what this module has switched off
  access-apply   check and apply now
A module: after a change, POST /modules/access_control/reload - never a restart.
"""

import json
import os
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
STATE = "disabled"
# Needed to stay licensed, updated and signed in. Never switched off by the owner's list.
PROTECTED = {"access_control", "den_license", "signup_license", "den_updates", "usage_counts", "ui_errors"}


def _kind() -> str:
    return "source" if (ROOT / ".git").exists() else "install"


def plan(allowed: Any, modules: list, ours: list) -> tuple[list, list]:
    """(to switch off, to switch back on). `modules` is the list from GET /modules; `ours` the names
    this module switched off before. Pure, so it is easy to test."""
    names = {m["name"]: m for m in modules if isinstance(m, dict) and m.get("name")}
    if allowed == "*" or not isinstance(allowed, list):
        return [], [n for n in ours if n in names]
    allow = set(allowed)
    off = [n for n, m in names.items() if n not in PROTECTED and n not in allow and m.get("enabled")]
    back = [n for n in ours if n in allow and n in names]
    return sorted(off), sorted(back)


class Module:
    def initialize(self, ctx):
        self.ctx = ctx
        self.kind = _kind()
        self._stop = threading.Event()
        self._thread = None
        self._lock = threading.Lock()
        ctx.register_command("access-state", self.state, "What the owner allows this person to use")
        ctx.register_command("access-apply", self.apply, "Apply the owner's module list now")

    def start(self):
        if self.kind == "install":
            self._thread = threading.Thread(target=self._loop, name="den-access", daemon=True)
            self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    # ------------------------------------------------------------ rule
    def _rule(self) -> Any:
        dep = self.ctx.dependency("den_license")
        if dep is None:
            return None
        st = dep.client.state()
        return st.get("modules", "*") if st.get("status") == "ok" else None

    def state(self, _a: str = "") -> dict[str, Any]:
        return {"kind": self.kind, "allowed": self._rule(), "switched_off": self.ctx.get_state(STATE, [])}

    # ------------------------------------------------------------ talking to this Den
    def _call(self, method: str, path: str) -> Any:
        port = os.environ.get("PORT", "8787")
        req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method, data=b"" if method == "POST" else None,
                                     headers={"X-API-Key": self.ctx.secret("API_KEY") or "", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read(2 * 1024 * 1024).decode() or "{}")

    def apply(self, _a: str = "") -> dict[str, Any]:
        if self.kind != "install":
            return {"ok": True, "skipped": "owner"}
        allowed = self._rule()
        if allowed is None:
            return {"ok": True, "skipped": "no licence"}
        with self._lock:
            ours = list(self.ctx.get_state(STATE, []))
            try:
                mods = self._call("GET", "/modules").get("modules", [])
            except (urllib.error.URLError, OSError, ValueError) as e:
                self.ctx.log.info("access: can't read the module list (%s)", type(e).__name__)
                return {"ok": False, "error": "modules list unavailable"}
            off, back = plan(allowed, mods, ours)
            done_off, done_on = [], []
            for name in off:
                try:
                    self._call("POST", f"/modules/{name}/disable")
                    done_off.append(name)
                    if name not in ours:
                        ours.append(name)
                except (urllib.error.URLError, OSError, ValueError) as e:
                    self.ctx.log.info("access: couldn't switch off %s (%s)", name, type(e).__name__)
            for name in back:
                try:
                    self._call("POST", f"/modules/{name}/enable")
                    done_on.append(name)
                    ours.remove(name)
                except (urllib.error.URLError, OSError, ValueError) as e:
                    self.ctx.log.info("access: couldn't switch on %s (%s)", name, type(e).__name__)
            if allowed == "*" or not off:
                ours = [n for n in ours if n not in done_on]
            self.ctx.set_state(STATE, sorted(set(ours)))
        if done_off or done_on:
            self.ctx.log.info("access: switched off %s, on %s", done_off, done_on)
        return {"ok": True, "switched_off": done_off, "switched_on": done_on}

    def _loop(self):
        if self._stop.wait(45):
            return
        period = max(1, int(self.ctx.config.get("check_minutes") or 10)) * 60
        while not self._stop.is_set():
            try:
                self.apply()
            except Exception as e:   # noqa: BLE001
                self.ctx.log.info("access: %s", type(e).__name__)
            if self._stop.wait(period):
                return
