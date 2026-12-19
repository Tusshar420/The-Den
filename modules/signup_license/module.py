"""
First-open sign-up for a colleague's Den (install mode).

The person types their name and email once. This module sends them to the central server
(`POST {central_url}/v1/signup`, docs/API_CONTRACT.md section 1), receives the licence in the reply,
and switches the Den on through the existing licence system (`den_license`'s `install`, which checks
the signature against the public key baked into this install and checks in straight away).

Nothing new in the core: the sign-up progress lives in this module's own state, the licence lives
where den_license already keeps it.

Commands (POST /modules/commands/<name>, body {"arg": "<json>"}). Every reply is a dict with
`ok`, `code` and a plain-language `message`; `next` tells the screen where to go
(`done`, `check_email`, `paste`, `retry`, `wait`, `fix`). They never raise for an expected problem.

    den-signup-state                 -> {show, status, name, email, last_error, configured, version, owner_name, ...}
    den-signup        {name, email}  -> sign up and switch on
    den-signup-paste  {token}        -> backup path: the licence key from the email
    den-signup-activate              -> retry switching on with a licence already received
    den-signup-check                 -> waiting for the owner: ask the server if the request was approved

State (`ctx.get_state("signup")`): {status: needed|waiting|sent|rejected|done, request_id (only while waiting), name, email, signed_up_at,
last_error, pending_token}. `pending_token` only exists between "the server sent a licence" and
"it was switched on", so a failed activation can be retried without signing up again.

Config: `central_url` and `public_key` (written by the installer build; empty = this copy isn't set
up for sign-up and nothing is sent), `owner_name` (used in two messages), `timeout_seconds`.
"""

import base64
import binascii
import json
import re
import socket
import threading
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
STATE = "signup"
MAX_REPLY = 64 * 1024
MAX_TOKEN = 16 * 1024
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}

# Same rules as server/app.py (tidy_name / tidy_email), so the Den never sends what the server refuses.
_EMAIL_RE = re.compile(r"^[^@\s<>()\[\]\\,;:\"]{1,64}@[^@\s<>()\[\]\\,;:\"]+\.[^@\s<>()\[\]\\,;:\"]+$")

# Words from docs/COPY_SHAREABLE.md.
MSG = {
    "name_empty": "Please type your name.",
    "name_long": "That's a bit long. Please keep it under 80 letters.",
    "email_empty": "Please type your email.",
    "email_bad": "That email doesn't look right. Check it for typos, like name@company.com.",
    "offline": "You're offline. The Den needs the internet once to set up your licence. "
               "Check your Wi-Fi, then press Try again.",
    "failed": "That didn't work. It's not you, it's us. Nothing was lost. Please try again in a minute.",
    "rate_limited": "Too many tries in a row. Please wait a few minutes, then try again.",
    "busy": "We're already setting things up. Please wait a moment.",
    "not_configured": "This copy of The Den isn't set up for sign-up. Ask {owner} for a new installer.",
    "owner_den": "This is the owner's Den, so it doesn't need a sign-up.",
    "exists": "You've signed up before, so we've emailed your licence to {email} again.",
    "email_failed": "You've signed up before, but we couldn't send the email to {email} just now. "
                    "Please press Try again in a few minutes, or ask {owner}.",
    "check_email": "We've sent your licence to {email}. It should arrive in a few minutes.",
    "auto_failed": "We couldn't switch on The Den by itself. Paste the key from your email to finish.",
    "token_empty": "Please paste the key from your email.",
    "token_bad": "That key didn't work. Make sure you copied all of it, from the first letter to the last.",
    "machine": "This licence is already in use on another computer. Ask {owner} to move it to this one.",
    "revoked": "This licence has been switched off. Ask {owner} for help.",
    "nothing_pending": "There's no licence waiting to be switched on. Please sign up or paste your key.",
    "waiting": "Thanks, {first}! Your request is with {owner}. The Den switches on by itself as soon as it's approved.",
    "rejected": "This sign-up wasn't approved. Please contact {owner}.",
    "lost_request": "We can't find your waiting request any more. If you got a licence email, paste the key from it.",
    "done": "You're all set, {first}! The Den is ready.",
    "already_done": "The Den is already switched on. You don't need to sign up again.",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _kind() -> str:
    return "source" if (ROOT / ".git").exists() else "install"


def _has_control(text: str) -> bool:
    return any(unicodedata.category(c) in ("Cc", "Cf") for c in text)


def tidy_name(v: Any) -> tuple[Optional[str], str]:
    """(clean name, "") or (None, error code)."""
    if not isinstance(v, str) or not v.strip():
        return None, "name_empty"
    name = " ".join(v.split())
    if len(name) > 80:
        return None, "name_long"
    if _has_control(name):
        return None, "name_empty"
    return name, ""


def tidy_email(v: Any) -> tuple[Optional[str], str]:
    if not isinstance(v, str) or not v.strip():
        return None, "email_empty"
    email = v.strip().lower()
    if len(email) > 254 or _has_control(email) or not _EMAIL_RE.match(email):
        return None, "email_bad"
    domain = email.rpartition("@")[2]
    if domain.startswith(".") or domain.endswith(".") or ".." in domain:
        return None, "email_bad"
    return email, ""


def clean_token(v: Any) -> str:
    """Email apps break long keys across lines: drop every space and line break."""
    return "".join(str(v or "").split())


def check_central_url(url: str) -> Optional[str]:
    """The sign-up address, tidied, or None if it isn't safe to send a name and email to.
    HTTPS only, except plain http to this computer for local testing."""
    url = (url or "").strip().rstrip("/")
    try:
        p = urlparse(url)
    except ValueError:
        return None
    if not p.hostname or p.username or p.password or p.query or p.fragment:
        return None
    if p.scheme == "https" or (p.scheme == "http" and p.hostname in LOCAL_HOSTS):
        return url
    return None


def check_public_key(key: str) -> Optional[str]:
    key = (key or "").strip()
    try:
        raw = base64.b64decode(key, validate=True)
    except (binascii.Error, ValueError):
        return None
    return key if len(raw) == 32 else None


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
        self.kind = _kind()
        self._busy = threading.Lock()
        cmds = [("den-signup-state", self.state, "Sign-up: should the sign-up screen show, and where it is up to")]
        if self.kind == "install":
            cmds += [
                ("den-signup", self.signup, "Sign-up: send name and email, receive the licence, switch on"),
                ("den-signup-paste", self.paste, "Sign-up: switch on with the licence key from the email"),
                ("den-signup-activate", self.activate, "Sign-up: retry switching on with the licence received"),
                ("den-signup-check", self.check, "Sign-up: has the owner approved the waiting request yet?"),
            ]
        for name, fn, desc in cmds:
            ctx.register_command(name, fn, desc)

    def start(self):
        self._stop = threading.Event()
        self._thread = None
        if self.kind == "install":
            self._thread = threading.Thread(target=self._watch, name="den-signup-watch", daemon=True)
            self._thread.start()

    def stop(self):
        stop = getattr(self, "_stop", None)
        if stop:
            stop.set()
        t = getattr(self, "_thread", None)
        if t:
            t.join(timeout=5)

    def _watch(self):
        """While a request is waiting, ask the server now and then, so the Den switches on even if the
        sign-up screen was closed."""
        while not self._stop.wait(30):
            try:
                if self._get().get("status") == "waiting":
                    self.check()
            except Exception as e:   # noqa: BLE001
                self.ctx.log.info("sign-up watch: %s", type(e).__name__)

    # ------------------------------------------------------------ helpers
    def _owner(self) -> str:
        return (self.ctx.config.get("owner_name") or "").strip() or "the person who shared The Den with you"

    def _get(self) -> dict[str, Any]:
        st = self.ctx.get_state(STATE, None)
        if not isinstance(st, dict):
            st = {"status": "needed", "name": "", "email": "", "signed_up_at": None, "last_error": ""}
        return dict(st)

    def _put(self, st: dict[str, Any]) -> None:
        self.ctx.set_state(STATE, st)

    def _licence(self):
        return self.ctx.dependency("den_license")

    def _licence_status(self) -> str:
        dep = self._licence()
        if dep is None:
            return "unknown"
        try:
            return str(dep.client.state().get("status") or "none")
        except Exception as e:   # noqa: BLE001
            self.ctx.log.info("licence state: %s", e)
            return "unknown"

    def _config(self) -> tuple[Optional[str], Optional[str]]:
        return check_central_url(self.ctx.config.get("central_url", "")), \
            check_public_key(self.ctx.config.get("public_key", ""))

    def _version(self) -> str:
        try:
            return (ROOT / "VERSION").read_text().strip()
        except OSError:
            return ""

    def _fail(self, st: dict[str, Any], code: str, nxt: str, message: str, field: str = "",
              save: bool = True) -> dict[str, Any]:
        if save:
            st["last_error"] = message
            self._put(st)
        out = {"ok": False, "code": code, "next": nxt, "message": message, "status": st.get("status", "needed")}
        if field:
            out["field"] = field
        return out

    def _first(self, st: dict[str, Any]) -> str:
        parts = (st.get("name") or "").split()
        return parts[0] if parts else "there"

    # ------------------------------------------------------------ state
    def state(self, _arg_text: str = "") -> dict[str, Any]:
        st = self._get()
        central, key = self._config()
        lic = self._licence_status() if self.kind == "install" else "owner"
        show = self.kind == "install" and st.get("status") != "done" and lic != "ok"
        return {"show": show, "kind": self.kind, "status": st.get("status", "needed"),
                "name": st.get("name", ""), "email": st.get("email", ""),
                "signed_up_at": st.get("signed_up_at"), "last_error": st.get("last_error", ""),
                "licence_status": lic, "pending": bool(st.get("pending_token")),
                "configured": bool(central and key), "version": self._version(),
                "owner_name": (self.ctx.config.get("owner_name") or "").strip()[:80]}

    # ------------------------------------------------------------ sign up
    def signup(self, arg_text: str = "") -> dict[str, Any]:
        a = _arg(arg_text)
        st = self._get()
        if self.kind != "install":
            return self._fail(st, "owner_den", "done", MSG["owner_den"], save=False)
        name, err = tidy_name(a.get("name"))
        if err:
            return self._fail(st, err, "fix", MSG[err], field="name", save=False)
        email, err = tidy_email(a.get("email"))
        if err:
            return self._fail(st, err, "fix", MSG[err], field="email", save=False)
        if st.get("status") == "done" and self._licence_status() == "ok":
            return {"ok": True, "code": "already_done", "next": "done", "message": MSG["already_done"],
                    "status": "done"}
        central, key = self._config()
        if not (central and key):
            return self._fail(st, "not_configured", "fix", MSG["not_configured"].format(owner=self._owner()))
        if not self._busy.acquire(blocking=False):       # a double click: one sign-up at a time
            return self._fail(st, "busy", "wait", MSG["busy"], save=False)
        try:
            return self._signup(st, name, email, central, key)
        finally:
            self._busy.release()

    def _signup(self, st, name, email, central, key) -> dict[str, Any]:
        st.update(name=name, email=email)
        code, body = self._post(central + "/v1/signup", {"name": name, "email": email})
        if code == 0:
            return self._fail(st, body.get("error", "offline"), "retry", body.get("message") or MSG["offline"])
        server_msg = body.get("message") if isinstance(body.get("message"), str) and 0 < len(body["message"]) <= 300 else ""

        if code == 201:
            token = clean_token(((body.get("licence") or {}) if isinstance(body.get("licence"), dict) else {}).get("token"))
            if not token or len(token) > MAX_TOKEN:
                self.ctx.log.warning("sign-up: 201 without a usable licence")
                st.update(status="sent", signed_up_at=st.get("signed_up_at") or _now_iso())
                return self._fail(st, "auto_failed", "paste", MSG["auto_failed"])
            st.update(status="sent", signed_up_at=st.get("signed_up_at") or _now_iso(), pending_token=token)
            self._put(st)                                 # licence received and kept before we try it
            return self._activate(st, token, central, key, auto=True)

        if code == 202:
            rid = body.get("request_id")
            if isinstance(rid, str) and 10 <= len(rid) <= 100:
                st["request_id"] = rid
            st.update(status="waiting", signed_up_at=st.get("signed_up_at") or _now_iso(), last_error="")
            self._put(st)
            return {"ok": True, "code": "pending", "next": "approval", "status": "waiting",
                    "message": MSG["waiting"].format(first=self._first(st), owner=self._owner())}

        if code == 200 and body.get("status") == "exists":
            if body.get("email_sent") is not True:        # never say "emailed" when the server could not send it
                return self._fail(st, "email_failed", "retry", MSG["email_failed"].format(email=email, owner=self._owner()))
            st.update(status="sent", signed_up_at=st.get("signed_up_at") or _now_iso(), last_error="")
            self._put(st)
            return {"ok": True, "code": "exists", "next": "check_email", "status": "sent",
                    "email_sent": bool(body.get("email_sent")),
                    "message": MSG["exists"].format(email=email)}

        if code == 429:
            return self._fail(st, "rate_limited", "retry", MSG["rate_limited"])
        if code in (400, 403):
            err = body.get("error") if isinstance(body.get("error"), str) else "bad_input"
            return self._fail(st, err[:40], "fix", server_msg or MSG["email_bad"],
                              field="email" if code == 403 else "")
        self.ctx.log.warning("sign-up: server answered %s", code)
        return self._fail(st, "server_error", "retry", MSG["failed"])

    # ------------------------------------------------------------ waiting for the owner
    def check(self, _arg_text: str = "") -> dict[str, Any]:
        """Ask the server whether the owner has decided. On approval, switch on with the licence."""
        st = self._get()
        if self.kind != "install":
            return self._fail(st, "owner_den", "done", MSG["owner_den"], save=False)
        if st.get("status") == "done":
            return {"ok": True, "code": "already_done", "next": "done", "message": MSG["already_done"], "status": "done"}
        central, key = self._config()
        if not (central and key):
            return self._fail(st, "not_configured", "fix", MSG["not_configured"].format(owner=self._owner()))
        rid = st.get("request_id")
        if not rid:
            return self._fail(st, "lost_request", "paste", MSG["lost_request"], save=False)
        if not self._busy.acquire(blocking=False):
            return self._fail(st, "busy", "wait", MSG["busy"], save=False)
        try:
            code, body = self._post(central + "/v1/signup/status", {"request_id": rid})
            wait = {"ok": True, "code": "pending", "next": "approval", "status": "waiting",
                    "message": MSG["waiting"].format(first=self._first(st), owner=self._owner())}
            if code != 200:
                return wait                                # offline or a hiccup: keep waiting quietly
            answer = body.get("status")
            if answer == "approved":
                lic = body.get("licence") if isinstance(body.get("licence"), dict) else {}
                token = clean_token(lic.get("token"))
                if not token or len(token) > MAX_TOKEN:
                    return wait
                st.update(pending_token=token, status="sent")
                self._put(st)
                return self._activate(st, token, central, key, auto=True)
            if answer == "rejected":
                st.update(status="rejected", last_error=MSG["rejected"].format(owner=self._owner()))
                self._put(st)
                return self._fail(st, "rejected", "rejected", MSG["rejected"].format(owner=self._owner()))
            if answer == "unknown":
                return self._fail(st, "lost_request", "paste", MSG["lost_request"], save=False)
            return wait
        finally:
            self._busy.release()

    # ------------------------------------------------------------ switch on
    def paste(self, arg_text: str = "") -> dict[str, Any]:
        st = self._get()
        if self.kind != "install":
            return self._fail(st, "owner_den", "done", MSG["owner_den"], save=False)
        token = clean_token(_arg(arg_text).get("token"))
        if not token:
            return self._fail(st, "token_empty", "fix", MSG["token_empty"], field="token", save=False)
        if len(token) > MAX_TOKEN:
            return self._fail(st, "token_bad", "fix", MSG["token_bad"], field="token", save=False)
        central, key = self._config()
        if not (central and key):
            return self._fail(st, "not_configured", "fix", MSG["not_configured"].format(owner=self._owner()))
        if not self._busy.acquire(blocking=False):
            return self._fail(st, "busy", "wait", MSG["busy"], save=False)
        try:
            return self._activate(st, token, central, key, auto=False)
        finally:
            self._busy.release()

    def activate(self, _arg_text: str = "") -> dict[str, Any]:
        st = self._get()
        if self.kind != "install":
            return self._fail(st, "owner_den", "done", MSG["owner_den"], save=False)
        token = st.get("pending_token")
        if not token:
            return self._fail(st, "nothing_pending", "paste", MSG["nothing_pending"], save=False)
        central, key = self._config()
        if not (central and key):
            return self._fail(st, "not_configured", "fix", MSG["not_configured"].format(owner=self._owner()))
        if not self._busy.acquire(blocking=False):
            return self._fail(st, "busy", "wait", MSG["busy"], save=False)
        try:
            return self._activate(st, token, central, key, auto=True)
        finally:
            self._busy.release()

    def _activate(self, st, token, central, key, auto: bool) -> dict[str, Any]:
        """Hand the licence to den_license with the BAKED public key (never the one from the server),
        which verifies it, stores it and checks in. Then read back the decision."""
        dep = self._licence()
        if dep is None:
            self.ctx.log.warning("activate: den_license isn't running")
            return self._fail(st, "auto_failed", "paste" if auto else "retry",
                              MSG["auto_failed"] if auto else MSG["failed"])
        try:
            result = dep.install(json.dumps({"token": token, "public_key": key, "server_url": central}))
        except Exception as e:   # noqa: BLE001 - LicenseError (bad or foreign key) or anything unexpected
            self.ctx.log.info("activate: licence not accepted (%s)", type(e).__name__)
            if auto:
                return self._fail(st, "auto_failed", "paste", MSG["auto_failed"])
            return self._fail(st, "token_bad", "fix", MSG["token_bad"], field="token")
        status = (result or {}).get("status") if isinstance(result, dict) else None
        if status != "ok":
            reason = str((result or {}).get("reason") or "") if isinstance(result, dict) else ""
            owner = self._owner()
            if "different computer" in reason:
                return self._fail(st, "machine", "fix", MSG["machine"].format(owner=owner), field="token")
            if "turned off" in reason:
                return self._fail(st, "revoked", "fix", MSG["revoked"].format(owner=owner), field="token")
            return self._fail(st, "token_bad", "fix", MSG["token_bad"], field="token")
        st.pop("pending_token", None)
        st.pop("request_id", None)
        st.update(status="done", last_error="", signed_up_at=st.get("signed_up_at") or _now_iso(),
                  activated_at=_now_iso())
        if not st.get("name") and result.get("name"):
            st["name"] = str(result["name"])[:80]
        self._put(st)
        self.ctx.log.info("signed up and switched on")
        return {"ok": True, "code": "done", "next": "done", "status": "done",
                "name": st.get("name", ""), "email": st.get("email", ""),
                "message": MSG["done"].format(first=self._first(st))}

    # ------------------------------------------------------------ network
    def _post(self, url: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """(HTTP code, JSON body). Code 0 = never got an answer; the body then holds the plain reason."""
        data = json.dumps(payload).encode()
        req = urllib.request.Request(url, data=data, method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": "TheDen-signup"})
        timeout = max(5, min(int(self.ctx.config.get("timeout_seconds") or 30), 120))
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, self._json(r.read(MAX_REPLY))
        except urllib.error.HTTPError as e:
            try:
                raw = e.read(MAX_REPLY)
            except Exception:   # noqa: BLE001
                raw = b""
            return e.code, self._json(raw)
        except (socket.timeout, TimeoutError):
            self.ctx.log.info("sign-up: no answer in %ss", timeout)
            return 0, {"error": "timeout", "message": MSG["failed"]}
        except urllib.error.URLError as e:
            if isinstance(e.reason, (socket.timeout, TimeoutError)):
                return 0, {"error": "timeout", "message": MSG["failed"]}
            self.ctx.log.info("sign-up: server not reachable (%s)", type(e.reason).__name__)
            return 0, {"error": "offline", "message": MSG["offline"]}
        except (OSError, ValueError) as e:
            self.ctx.log.info("sign-up: request failed (%s)", type(e).__name__)
            return 0, {"error": "offline", "message": MSG["offline"]}

    @staticmethod
    def _json(raw: bytes) -> dict[str, Any]:
        try:
            v = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {}
        return v if isinstance(v, dict) else {}
