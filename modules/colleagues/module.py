"""Owner's Colleagues page backend: talks to the central server's admin calls.

The central server (server/) holds sign-ups, licences and usage COUNTS. This module lets the owner,
from the Den, approve or turn down a sign-up, pick which modules each person can use, and pick which
updates they may take. Nothing about anybody's work is ever fetched: the server never has it.

Commands (POST /modules/commands/<name>, body {"arg": "<json>"}). Every reply has ok; on a problem
it has error (plain words) and the page shows it as is.
  colleagues-config          {url?, key?}          read (no key shown) or save the server address and admin key
  colleagues-list                                  everyone, with status, modules, updates, top features
  colleagues-approve         {id}
  colleagues-reject          {id}
  colleagues-key             {id}                  the licence key of an approved person (to give them by hand)
  colleagues-revoke          {id, revoked: bool}   switch a licence off or on
  colleagues-reset-computer  {id}                  let the person move to a new computer
  colleagues-access          {id, modules?, updates?}   modules: "*" or [names]; updates: {mode, upto}
  colleagues-catalog                               the modules that can be allowed, and the versions published

The admin key is saved in this module's private state (the Den's own database on this computer).
A module: after a change, POST /modules/colleagues/reload - never a restart.
"""

import ipaddress
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
# Never offered in the list: they keep a colleague's Den licensed, updated and signed in, or are owner-only.
NOT_OFFERED = {"access_control", "den_license", "signup_license", "den_updates", "usage_counts", "ui_errors",
               "colleagues", "hello", "den_analytics", "den_collab", "hostinger_deploys", "dev_server"}


def _arg(text: Any) -> dict:
    if isinstance(text, dict):
        return text
    try:
        v = json.loads(text or "{}")
    except ValueError:
        return {}
    return v if isinstance(v, dict) else {}


def _private(host: str) -> bool:
    if host in ("localhost",) or host.endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private or ip in ipaddress.ip_network("100.64.0.0/10")   # the last one: Tailscale


def clean_url(url: Any) -> str:
    """The server address, tidied, or "" if it isn't one. https anywhere; http only for this computer
    or a private/tailnet address (so the admin key never crosses the open internet in the clear)."""
    url = str(url or "").strip().rstrip("/")
    try:
        p = urlparse(url)
    except ValueError:
        return ""
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password or p.query or p.fragment or len(url) > 200:
        return ""
    if p.scheme == "http" and not _private(p.hostname):
        return ""
    return url


def module_catalog(root: Path = ROOT) -> list[dict]:
    rows = []
    for mf in sorted((root / "modules").glob("*/module.json")):
        try:
            data = json.loads(mf.read_text())
        except (OSError, ValueError):
            continue
        name = data.get("name") if isinstance(data, dict) else None
        if not isinstance(name, str) or name in NOT_OFFERED or name != mf.parent.name:
            continue
        desc = " ".join(str(data.get("description") or "").split())
        rows.append({"name": name, "label": name.replace("_", " ").capitalize(),
                     "description": (desc.split(". ")[0].rstrip(".") + ".") if desc else ""})
    return rows


class Module:
    def initialize(self, ctx):
        self.ctx = ctx
        for name, fn, desc in (
            ("colleagues-config", self.config, "Users: the central server address and admin key"),
            ("colleagues-list", self.list_, "Users: everyone who signed up"),
            ("colleagues-approve", lambda a: self._act(a, "approve"), "Users: approve a sign-up"),
            ("colleagues-reject", lambda a: self._act(a, "reject"), "Users: turn a sign-up down"),
            ("colleagues-key", self.key, "Users: the licence key of an approved person, to hand over"),
            ("colleagues-revoke", self.revoke, "Users: switch a licence off or on"),
            ("colleagues-reset-computer", lambda a: self._act(a, "reset-computer"), "Users: allow a new computer"),
            ("colleagues-access", self.access, "Users: modules and updates for one person"),
            ("colleagues-catalog", self.catalog, "Users: modules that can be allowed, and published versions"),
        ):
            ctx.register_command(name, fn, desc)

    # ------------------------------------------------------------ settings
    def _saved(self) -> dict:
        v = self.ctx.get_state("server", {})
        return v if isinstance(v, dict) else {}

    def config(self, arg_text: Any = "") -> dict[str, Any]:
        a = _arg(arg_text)
        saved = self._saved()
        if "url" in a or "key" in a:
            url = clean_url(a["url"]) if "url" in a else saved.get("url", "")
            if "url" in a and not url:
                return {"ok": False, "error": "That address doesn't look right. Use the full address, like https://den.example.com"}
            key = str(a["key"]).strip() if "key" in a and str(a["key"]).strip() else saved.get("key", "")
            if len(key) > 300:
                return {"ok": False, "error": "That key is too long."}
            self.ctx.set_state("server", {"url": url, "key": key})
            saved = self._saved()
        return {"ok": True, "url": saved.get("url", ""), "has_key": bool(saved.get("key")),
                "configured": bool(saved.get("url") and saved.get("key"))}

    # ------------------------------------------------------------ talking to the central server
    def _call(self, method: str, path: str, body: Any = None) -> dict[str, Any]:
        saved = self._saved()
        if not (saved.get("url") and saved.get("key")):
            return {"ok": False, "error": "Set the server address and admin key first.", "setup": True}
        data = json.dumps(body).encode() if body is not None else (b"{}" if method == "POST" else None)
        req = urllib.request.Request(saved["url"] + path, data=data, method=method, headers={
            "Authorization": "Bearer " + saved["key"], "Content-Type": "application/json", "User-Agent": "TheDen-colleagues"})
        timeout = max(5, min(int(self.ctx.config.get("timeout_seconds") or 20), 120))
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out = json.loads(r.read(4 * 1024 * 1024).decode() or "{}")
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read(65536).decode()).get("message")
            except Exception:   # noqa: BLE001
                msg = None
            if e.code == 401:
                msg = "The admin key was refused. Check it and save it again."
            elif e.code == 429:
                msg = "Too many tries. Wait a few minutes."
            return {"ok": False, "error": msg or f"The server answered with an error ({e.code}).", "code": e.code}
        except (urllib.error.URLError, OSError, ValueError) as e:
            self.ctx.log.info("colleagues: server not reachable (%s)", type(getattr(e, "reason", e)).__name__)
            return {"ok": False, "error": "Couldn't reach the central server. Check the address and that the server is running.",
                    "offline": True}
        return {"ok": True, **(out if isinstance(out, dict) else {})}

    # ------------------------------------------------------------ commands
    def list_(self, _a: Any = "") -> dict[str, Any]:
        out = self._call("GET", "/v1/admin/users")
        if out.get("ok"):
            users = out.get("users", [])
            out["pending"] = sum(1 for u in users if u.get("status") == "pending")
        return out

    def _uid(self, arg_text: Any):
        a = _arg(arg_text)
        uid = a.get("id")
        if not isinstance(uid, int) or isinstance(uid, bool) or uid <= 0:
            return None, a
        return uid, a

    def _act(self, arg_text: Any, what: str) -> dict[str, Any]:
        uid, _ = self._uid(arg_text)
        if uid is None:
            return {"ok": False, "error": "Pick a person first."}
        return self._call("POST", f"/v1/admin/users/{uid}/{what}", {} if what == "reset-computer" else None)

    def key(self, arg_text: Any) -> dict[str, Any]:
        uid, _ = self._uid(arg_text)
        if uid is None:
            return {"ok": False, "error": "Pick a person first."}
        return self._call("GET", f"/v1/admin/users/{uid}/licence")

    def revoke(self, arg_text: Any) -> dict[str, Any]:
        uid, a = self._uid(arg_text)
        if uid is None:
            return {"ok": False, "error": "Pick a person first."}
        return self._call("POST", f"/v1/admin/users/{uid}/revoke", {"revoked": bool(a.get("revoked", True))})

    def access(self, arg_text: Any) -> dict[str, Any]:
        uid, a = self._uid(arg_text)
        if uid is None:
            return {"ok": False, "error": "Pick a person first."}
        body = {k: a[k] for k in ("modules", "updates") if k in a}
        if not body:
            return {"ok": False, "error": "Nothing to change."}
        return self._call("POST", f"/v1/admin/users/{uid}/access", body)

    def catalog(self, _a: Any = "") -> dict[str, Any]:
        versions: list[str] = []
        dep = self.ctx.dependency("den_updates")
        if dep is not None:
            try:
                rows = dep.release_status().get("releases") or []
                versions = [str(r.get("version")) for r in rows if isinstance(r, dict) and r.get("version")]
            except Exception as e:   # noqa: BLE001
                self.ctx.log.info("colleagues: versions unavailable (%s)", type(e).__name__)
        try:
            current = (ROOT / "VERSION").read_text().strip()
        except OSError:
            current = ""
        if current and current not in versions:
            versions.append(current)
        return {"ok": True, "modules": module_catalog(), "versions": sorted(set(versions), key=lambda v: [int(x) if x.isdigit() else 0 for x in v.split(".")], reverse=True),
                "version": current}
