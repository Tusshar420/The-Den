"""
The Den central server: sign-ups, licence emails, licence check-ins, usage counts and the owner's
admin page. The exact requests and replies are in docs/API_CONTRACT.md; this file follows it.

Run it (one process, one worker - the licence engine keeps its lock in memory):
    python app.py
`python app.py` turns off uvicorn's access log, because that log would write IP addresses.
"""

import hashlib
import hmac
import json
import logging
import re
import secrets
import sqlite3
import threading
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

import features
from config import HERE, VERSION, Settings
from db import Database
from licensing import LicenseError, Licensing
import mail
from mail import Mailer

log = logging.getLogger("den-central")

MAX_BODY = 64 * 1024
TIME_FMT = "%Y-%m-%dT%H:%M:%SZ"
_TIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_FEATURE_RE = re.compile(r"^[a-z0-9][a-z0-9_:-]{0,59}$")
# One @, a dot after it, no spaces, and none of the characters that could upset an email header.
_EMAIL_RE = re.compile(r"^[^@\s<>()\[\]\\,;:\"]{1,64}@[^@\s<>()\[\]\\,;:\"]+\.[^@\s<>()\[\]\\,;:\"]+$")
MAX_USES = 10_000_000
MAX_ROWS = 200

SIGNUP_BAD = "Please enter your name and a valid email address."
TOO_MANY = "Too many tries. Please wait a few minutes."
SERVER_FAULT = "Something went wrong on our side. Please try again in a few minutes."


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime(TIME_FMT)


# ---------------------------------------------------------------- replies

def reply(code: int, body: Any) -> JSONResponse:
    return JSONResponse(body, status_code=code, headers={"Cache-Control": "no-store"})


def error(code: int, err: str, message: str) -> JSONResponse:
    return reply(code, {"error": err, "message": message})


# ---------------------------------------------------------------- rate limits (memory only)

class RateLimit:
    """At most `limit` hits per key in `window` seconds. Keys are IPs or hashes; never saved."""

    def __init__(self, limit: int, window: float):
        self.limit, self.window = limit, window
        self._hits: dict = {}
        self._lock = threading.Lock()
        self._swept = time.monotonic()

    def _recent(self, key: str, now: float) -> list:
        kept = [t for t in self._hits.get(key, []) if now - t < self.window]
        if kept:
            self._hits[key] = kept
        else:
            self._hits.pop(key, None)
        return kept

    def _sweep(self, now: float) -> None:
        if now - self._swept > self.window:
            for k in list(self._hits):
                self._recent(k, now)
            self._swept = now

    def over(self, key: str) -> bool:
        """Is this key already at the limit? (Does not count a hit.)"""
        with self._lock:
            return len(self._recent(key, time.monotonic())) >= self.limit

    def add(self, key: str) -> None:
        with self._lock:
            now = time.monotonic()
            self._sweep(now)
            self._hits.setdefault(key, []).append(now)

    def hit(self, key: str) -> bool:
        """Count a hit. True if this hit goes over the limit."""
        with self._lock:
            now = time.monotonic()
            self._sweep(now)
            recent = self._recent(key, now)
            if len(recent) >= self.limit:
                return True
            self._hits.setdefault(key, []).append(now)
            return False


class Lockout:
    """`limit` failures in `window` seconds locks the key out for `hold` seconds."""

    def __init__(self, limit: int, window: float, hold: float):
        self.fails = RateLimit(limit, window)
        self.hold = hold
        self._until: dict = {}
        self._lock = threading.Lock()

    def locked(self, key: str) -> bool:
        with self._lock:
            until = self._until.get(key)
            if until and time.monotonic() < until:
                return True
            self._until.pop(key, None)
            return False

    def fail(self, key: str) -> None:
        self.fails.add(key)
        if self.fails.over(key):
            with self._lock:
                self._until[key] = time.monotonic() + self.hold


# ---------------------------------------------------------------- reading a body strictly

class TooLarge(Exception):
    pass


class BadBody(Exception):
    pass


EMPTY = object()


def _no_dupes(pairs: list) -> dict:
    out = {}
    for k, v in pairs:
        if k in out:
            raise BadBody()
        out[k] = v
    return out


def _no_constants(_: str) -> Any:
    raise BadBody()   # NaN / Infinity are not JSON


async def read_json(request: Request) -> Any:
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > MAX_BODY:
        raise TooLarge()
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY:
            raise TooLarge()
    if not body.strip():
        return EMPTY
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise BadBody()
    try:
        return json.loads(body.decode("utf-8"), object_pairs_hook=_no_dupes, parse_constant=_no_constants)
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise BadBody()


def exact(obj: Any, keys: set) -> bool:
    return isinstance(obj, dict) and set(obj) == keys


def is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def has_control(text: str) -> bool:
    return any(unicodedata.category(c) in ("Cc", "Cf") for c in text)


def tidy_name(v: Any) -> Optional[str]:
    if not isinstance(v, str):
        return None
    name = " ".join(v.split())
    if not 1 <= len(name) <= 80 or has_control(name):
        return None
    return name


def tidy_email(v: Any) -> Optional[str]:
    if not isinstance(v, str):
        return None
    email = v.strip().lower()
    if len(email) > 254 or has_control(email) or not _EMAIL_RE.match(email):
        return None
    domain = email.rpartition("@")[2]
    if domain.startswith(".") or domain.endswith(".") or ".." in domain:
        return None
    return email


def parse_time(v: Any) -> Optional[datetime]:
    if not isinstance(v, str) or not _TIME_RE.match(v):
        return None
    try:
        return datetime.strptime(v, TIME_FMT).replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


# ---------------------------------------------------------------- the app

def create_app(settings: Settings, mailer: Optional[Mailer] = None) -> FastAPI:
    db = Database(settings.db_path)
    lic = Licensing(db, settings.signing_key_hex, settings.public_url)
    mailer = mailer or Mailer(settings)
    admin_html = HERE / "admin" / "index.html"

    signup_ip = RateLimit(5, 3600)          # contract: 5 sign-ups per IP per hour
    resend_email = RateLimit(3, 3600)       # re-sends to one address, so nobody can flood a colleague
    check_fails = Lockout(30, 600, 600)     # contract: 30 bad check-ins per IP in 10 minutes
    usage_ip = RateLimit(300, 600)          # generous: a whole office can share one IP
    usage_licence = RateLimit(20, 3600)     # one Den sends about every 6 hours
    admin_fails = Lockout(10, 600, 600)     # contract: 10 wrong keys per IP in 10 minutes
    signup_lock = threading.Lock()

    app = FastAPI(title="The Den central server", version=VERSION, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.db, app.state.licensing, app.state.mailer = db, lic, mailer

    # ------------------------------------------------------------ generic errors
    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            return error(404, "not_found", "There's nothing here.")
        if exc.status_code == 405:
            return error(405, "method_not_allowed", "That isn't allowed here.")
        return error(exc.status_code, "error", "That request didn't work.")

    @app.exception_handler(Exception)
    async def server_error(request: Request, exc: Exception):
        log.error("unexpected error on %s (%s)", request.url.path, type(exc).__name__)
        return error(500, "server_error", SERVER_FAULT)

    @app.middleware("http")
    async def no_store(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    # ------------------------------------------------------------ 1. sign-up
    def do_signup(name: str, email: str) -> tuple:
        """('created' | 'exists', user id, stored name, token). Never makes a second user for one email."""
        with signup_lock:
            user = db.user_by_email(email)
            if user:
                token = lic.token_for(user["licence_id"])
                if token is None:                      # licence record gone: issue a fresh one
                    record, token = lic.create(user["name"])
                    db.set_licence(user["id"], record["id"])
                return "exists", user["id"], user["name"], token
            record, token = lic.create(name)
            try:
                user_id = db.add_user(record["name"], email, now_iso(), record["id"])
            except sqlite3.IntegrityError:
                lic.remove(record["id"])
                raise
            return "created", user_id, record["name"], token

    def send_licence(user_id: int, name: str, email: str, token: str, again: bool) -> bool:
        """Send (with retries) and keep a note of the result for the owner. True if it went out."""
        result = mailer.send_licence(name, email, token, again)
        try:
            if result:
                db.resolve_mail_failures(user_id, now_iso())
            else:
                reason = getattr(result, "reason", "")
                db.add_mail_failure(user_id, "licence_again" if again else "welcome_licence",
                                    reason if reason in mail.REASONS else "other",
                                    max(1, getattr(result, "attempts", 1)), now_iso())
        except Exception as e:   # noqa: BLE001 - the user and licence are saved; the reply must still go out
            log.error("could not record the licence email result (%s)", type(e).__name__)
        return bool(result)

    @app.post("/v1/signup")
    async def signup(request: Request):
        ip = client_ip(request)
        if signup_ip.hit(ip):
            return error(429, "rate_limited", TOO_MANY)
        try:
            body = await read_json(request)
        except TooLarge:
            return error(413, "too_large", "That was too much to send.")
        except BadBody:
            return error(400, "bad_input", SIGNUP_BAD)
        if not exact(body, {"name", "email"}):
            return error(400, "bad_input", SIGNUP_BAD)
        name, email = tidy_name(body["name"]), tidy_email(body["email"])
        if not name or not email:
            return error(400, "bad_input", SIGNUP_BAD)
        domains = settings.allowed_domains
        if domains and email.rpartition("@")[2] not in domains:
            listed = ", ".join("@" + d for d in domains)
            return error(403, "domain_not_allowed", f"Sign-up is only open to {listed} email addresses.")

        status, user_id, stored_name, token = await run_in_threadpool(do_signup, name, email)
        if status == "exists":
            if resend_email.hit(hashlib.sha256(email.encode()).hexdigest()):
                return error(429, "rate_limited", TOO_MANY)
            sent = await run_in_threadpool(send_licence, user_id, stored_name, email, token, True)
            return reply(200, {"status": "exists", "email_sent": sent,
                               "message": "You're already signed up. We've emailed your licence again."})
        sent = await run_in_threadpool(send_licence, user_id, stored_name, email, token, False)
        return reply(201, {"status": "created",
                           "licence": {"token": token, "public_key": lic.public_key,
                                       "server_url": settings.public_url},
                           "email_sent": sent})

    # ------------------------------------------------------------ 2. licence check-in
    @app.post("/den-license/v1/check")
    async def licence_check(request: Request):
        ip = client_ip(request)
        if check_fails.locked(ip):
            return reply(429, {"valid": False, "reason": "rate_limited"})
        try:
            body = await read_json(request)
        except TooLarge:
            check_fails.fail(ip)
            return reply(413, {"valid": False, "reason": "too_large"})
        except BadBody:
            body = None
        ok = (exact(body, {"token", "machine", "version"})
              and isinstance(body["token"], str) and 0 < len(body["token"]) <= 8192
              and isinstance(body["machine"], str) and 1 <= len(body["machine"]) <= 64
              and isinstance(body["version"], str) and len(body["version"]) <= 40)
        data = None
        if ok:
            try:
                data = lic.read_verified(body["token"])
            except LicenseError:
                data = None
        if data is None:
            check_fails.fail(ip)
            return reply(400, {"valid": False, "reason": "bad_request"})
        result = await run_in_threadpool(lic.check, data, body["machine"], body["version"])
        return reply(200, result)

    # ------------------------------------------------------------ 3. usage counts
    def usage_rows(counts: Any) -> Optional[list]:
        if not isinstance(counts, list) or len(counts) > MAX_ROWS:
            return None
        latest = datetime.now(timezone.utc) + timedelta(days=1)
        rows, seen = [], set()
        for c in counts:
            if not exact(c, {"feature", "uses", "last_used"}):
                return None
            feature, uses, when = c["feature"], c["uses"], parse_time(c["last_used"])
            if not (isinstance(feature, str) and _FEATURE_RE.match(feature)) or feature in seen:
                return None
            if not is_int(uses) or not 0 <= uses <= MAX_USES or when is None or when > latest:
                return None
            seen.add(feature)
            rows.append((feature, uses, c["last_used"]))
        return rows

    @app.post("/v1/usage")
    async def usage(request: Request):
        ip = client_ip(request)
        if usage_ip.hit(ip):
            return reply(429, {"ok": False, "reason": "rate_limited"})
        try:
            body = await read_json(request)
        except TooLarge:
            return reply(413, {"ok": False, "reason": "too_large"})
        except BadBody:
            return reply(400, {"ok": False, "reason": "bad_request"})
        bad = reply(400, {"ok": False, "reason": "bad_request"})
        if not (exact(body, {"token", "machine", "counts"}) and isinstance(body["token"], str)
                and 0 < len(body["token"]) <= 8192
                and isinstance(body["machine"], str) and 1 <= len(body["machine"]) <= 64):
            return bad
        rows = usage_rows(body["counts"])
        if rows is None:
            return bad
        try:
            data = lic.read_verified(body["token"])
        except LicenseError:
            return bad
        refusal = lic.usage_refusal(data, body["machine"])
        if refusal:
            return reply(401, {"ok": False, "reason": refusal})
        if usage_licence.hit(str(data.get("id"))):
            return reply(429, {"ok": False, "reason": "rate_limited"})
        user = db.user_by_licence(data["id"])
        if user is None:
            # A licence the owner made by hand (no sign-up behind it): valid, but no one to file it under.
            return reply(200, {"ok": True, "stored": 0})
        stored = await run_in_threadpool(db.upsert_usage, user["id"], rows)
        return reply(200, {"ok": True, "stored": stored})

    # ------------------------------------------------------------ 4. admin
    key_digest = hashlib.sha256(settings.admin_key.encode()).digest() if settings.admin_key else None

    def admin_refusal(request: Request) -> Optional[JSONResponse]:
        ip = client_ip(request)
        if admin_fails.locked(ip):
            return error(429, "rate_limited", TOO_MANY)
        auth = request.headers.get("authorization", "")
        given = auth[7:].strip() if auth[:7].lower() == "bearer " else ""
        good = bool(key_digest and given) and hmac.compare_digest(
            hashlib.sha256(given.encode()).digest(), key_digest)
        if not good:
            admin_fails.fail(ip)
            return error(401, "unauthorized", "Admin key missing or wrong.")
        return None

    def feature_rows(rows: list) -> list:
        out = [{"feature": r["feature"], "label": features.label(r["feature"]), "uses": r["uses"],
                "last_used": r["last_used"]} for r in rows]
        return sorted(out, key=lambda f: (-f["uses"], f["feature"]))

    def user_summary(u: sqlite3.Row, rows: list, rec: Optional[dict]) -> dict:
        all_features = feature_rows(rows)
        top = [{"feature": f["feature"], "label": f["label"], "uses": f["uses"]}
               for f in all_features if f["feature"] != "app_open"][:3]
        return {"id": u["id"], "name": u["name"], "email": u["email"], "joined_at": u["joined_at"],
                "last_used": max((r["last_used"] for r in rows), default=None),
                "licence_status": Licensing.status(rec), "top_features": top,
                "feature_count": len([f for f in all_features if f["feature"] != "app_open"]),
                "total_uses": sum(f["uses"] for f in all_features if f["feature"] != "app_open")}

    def find_user(user_id: str) -> Optional[sqlite3.Row]:
        if not user_id.isdigit() or len(user_id) > 12:
            return None
        return db.user_by_id(int(user_id))

    no_user = lambda: error(404, "not_found", "No such user.")   # noqa: E731

    @app.get("/v1/admin/users")
    async def admin_users(request: Request):
        refused = admin_refusal(request)
        if refused:
            return refused
        usage_map, recs = db.usage_by_user(), lic.records()
        totals: dict = {}
        for rows in usage_map.values():
            for r in rows:
                if r["feature"] != "app_open":
                    totals[r["feature"]] = totals.get(r["feature"], 0) + r["uses"]
        return reply(200, {
            "users": [user_summary(u, usage_map.get(u["id"], []), recs.get(u["licence_id"])) for u in db.users()],
            # Optional extra (contract section 7): every feature's uses across everyone, for the "Most used" tile.
            "feature_totals": sorted(({"feature": f, "label": features.label(f), "uses": n} for f, n in totals.items()),
                                     key=lambda x: (-x["uses"], x["feature"])),
        })

    @app.get("/v1/admin/users/{user_id}")
    async def admin_user(user_id: str, request: Request):
        refused = admin_refusal(request)
        if refused:
            return refused
        u = find_user(user_id)
        if not u:
            return no_user()
        rows = db.usage_for(u["id"])
        return reply(200, {"user": user_summary(u, rows, lic.record(u["licence_id"])),
                           "features": feature_rows(rows)})

    @app.get("/v1/admin/users/{user_id}/features")
    async def admin_user_features(user_id: str, request: Request):
        refused = admin_refusal(request)
        if refused:
            return refused
        u = find_user(user_id)
        if not u:
            return no_user()
        return reply(200, {"features": feature_rows(db.usage_for(u["id"]))})

    @app.post("/v1/admin/users/{user_id}/revoke")
    async def admin_revoke(user_id: str, request: Request):
        refused = admin_refusal(request)
        if refused:
            return refused
        u = find_user(user_id)
        if not u:
            return no_user()
        try:
            body = await read_json(request)
        except (TooLarge, BadBody):
            body = None
        if not (exact(body, {"revoked"}) and isinstance(body["revoked"], bool)):
            return error(400, "bad_input", "Send {\"revoked\": true} or {\"revoked\": false}.")
        if not await run_in_threadpool(lic.revoke, u["licence_id"], body["revoked"]):
            return no_user()
        return reply(200, {"ok": True})

    @app.post("/v1/admin/users/{user_id}/reset-computer")
    async def admin_reset_computer(user_id: str, request: Request):
        refused = admin_refusal(request)
        if refused:
            return refused
        u = find_user(user_id)
        if not u:
            return no_user()
        try:
            body = await read_json(request)
        except (TooLarge, BadBody):
            body = None
        if not (body is EMPTY or body == {}):
            return error(400, "bad_input", "This call takes no details.")
        if not await run_in_threadpool(lic.reset_computer, u["licence_id"]):
            return no_user()
        return reply(200, {"ok": True})

    @app.get("/v1/admin/email-failures")
    async def admin_email_failures(request: Request):
        refused = admin_refusal(request)
        if refused:
            return refused
        rows = db.mail_failures()
        return reply(200, {
            "failures": [{"id": r["id"], "user_id": r["user_id"], "name": r["name"], "email": r["email"],
                          "kind": r["kind"], "reason": r["reason"],
                          "message": mail.REASONS.get(r["reason"], mail.REASONS["other"]),
                          "attempts": r["attempts"], "failed_at": r["failed_at"],
                          "resolved_at": r["resolved_at"]} for r in rows],
            "open": sum(1 for r in rows if r["resolved_at"] is None),
        })

    @app.get("/admin")
    async def admin_page():
        nonce = secrets.token_urlsafe(16)
        page = admin_html.read_text(encoding="utf-8").replace("__NONCE__", nonce)
        csp = ("default-src 'none'; "
               f"script-src 'nonce-{nonce}'; "
               "style-src 'unsafe-inline' https://fonts.googleapis.com; "
               "font-src https://fonts.gstatic.com; img-src data:; connect-src 'self'; "
               "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        return HTMLResponse(page, headers={"Content-Security-Policy": csp, "X-Frame-Options": "DENY"})

    # ------------------------------------------------------------ 5. health
    @app.get("/v1/health")
    async def health():
        try:
            db.ping()
        except Exception:   # noqa: BLE001
            return reply(503, {"ok": False})
        return reply(200, {"ok": True, "version": VERSION})

    return app


def build_from_env() -> FastAPI:
    import config
    config.load_env_file(HERE / ".env")
    return create_app(config.from_env())


def __getattr__(name: str) -> Any:
    """`uvicorn app:app` builds the app on first use, so importing this file needs no settings."""
    if name == "app":
        globals()["app"] = build_from_env()
        return globals()["app"]
    raise AttributeError(name)


def main() -> None:
    import uvicorn

    import config
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    config.load_env_file(HERE / ".env")
    try:
        settings = config.from_env()
    except config.ConfigError as e:
        raise SystemExit(f"Can't start: {e}")
    for warning in mail.mail_warnings(settings):
        log.warning(warning)
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, workers=1,
                access_log=False, proxy_headers=True, forwarded_allow_ips=settings.forwarded_allow_ips,
                server_header=False)


if __name__ == "__main__":
    main()

