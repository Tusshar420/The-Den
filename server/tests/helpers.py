"""Shared test helpers: a fresh server in a temp folder, and a tiny client that calls the app directly.

The client speaks ASGI to the app in-process (no port, no httpx needed). Each request can set the
caller's IP, which is how the rate-limit tests pretend to be different computers.
"""

import asyncio
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Any, Optional

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import config
from app import create_app
from mail import SendResult

ADMIN_KEY = "test-admin-key-0123456789"


def throwaway_key() -> str:
    return Ed25519PrivateKey.generate().private_bytes(
        serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()).hex()


class Reply:
    def __init__(self, status: int, headers: dict, body: bytes):
        self.status, self.headers, self.body = status, headers, body

    @property
    def text(self) -> str:
        return self.body.decode("utf-8")

    def json(self) -> Any:
        return json.loads(self.body)


class Client:
    def __init__(self, app):
        self.app = app

    def request(self, method: str, path: str, body: Any = None, *, raw: Optional[bytes] = None,
                headers: Optional[dict] = None, ip: str = "10.0.0.1",
                content_type: Optional[str] = "application/json") -> Reply:
        data = raw if raw is not None else (b"" if body is None else json.dumps(body).encode())
        hdrs = {"host": "testserver", "content-length": str(len(data))}
        if data and content_type:
            hdrs["content-type"] = content_type
        hdrs.update({k.lower(): v for k, v in (headers or {}).items()})
        scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method,
                 "scheme": "http", "path": path, "raw_path": path.encode(), "query_string": b"",
                 "root_path": "", "headers": [(k.encode(), v.encode()) for k, v in hdrs.items()],
                 "client": (ip, 50000), "server": ("testserver", 80)}
        sent = {"done": False}
        out = {"status": 0, "headers": {}, "body": b""}

        async def receive():
            if not sent["done"]:
                sent["done"] = True
                return {"type": "http.request", "body": data, "more_body": False}
            await asyncio.sleep(3600)

        async def send(msg):
            if msg["type"] == "http.response.start":
                out["status"] = msg["status"]
                out["headers"] = {k.decode().lower(): v.decode() for k, v in msg["headers"]}
            elif msg["type"] == "http.response.body":
                out["body"] += msg.get("body", b"")

        async def run():
            try:
                await self.app(scope, receive, send)
            except Exception:
                if not out["status"]:     # a 500 reply is sent first, then the error is re-raised
                    raise

        asyncio.run(run())
        return Reply(out["status"], out["headers"], out["body"])

    def post(self, path: str, body: Any = None, **kw) -> Reply:
        return self.request("POST", path, body, **kw)

    def get(self, path: str, **kw) -> Reply:
        return self.request("GET", path, **kw)

    def admin(self, method: str, path: str, body: Any = None, key: str = ADMIN_KEY, **kw) -> Reply:
        headers = {"Authorization": f"Bearer {key}"}
        return self.request(method, path, body, headers=headers, **kw)


class FakeMailer:
    """Records what would be sent. `fail=True` acts like a broken mail service."""

    def __init__(self, fail: bool = False):
        self.fail, self.sent = fail, []

    def send_licence(self, name, email, licence_key, again=False):
        if self.fail:
            return SendResult(False, 3, "connection")
        self.sent.append({"name": name, "email": email, "token": licence_key, "again": again})
        return SendResult(True, 1)


class ServerTest(unittest.TestCase):
    """A fresh server (own temp folder, own throwaway signing key) for every test."""

    env: dict = {}
    use_real_mailer = False

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="den-central-test-"))
        self.key_hex = throwaway_key()
        env = {"DEN_SIGNING_KEY": self.key_hex, "ADMIN_KEY": ADMIN_KEY,
               "DEN_DB_PATH": str(self.tmp / "den.db"), "DEN_PUBLIC_URL": "https://den.example.com",
               "REQUIRE_APPROVAL": "0", "MAIL_MODE": "file", "MAIL_OUTBOX": str(self.tmp / "outbox")}
        env.update(self.env)
        self.settings = config.from_env(env)
        self.mailer = None if self.use_real_mailer else FakeMailer()
        self.app = create_app(self.settings, mailer=self.mailer)
        self.client = Client(self.app)

    def tearDown(self):
        self.app.state.db.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # handy shortcuts
    def signup(self, name="Priya Shah", email="priya@example.com", **kw) -> Reply:
        return self.client.post("/v1/signup", {"name": name, "email": email}, **kw)

    def new_user(self, name="Priya Shah", email="priya@example.com", ip="10.9.9.9") -> dict:
        r = self.signup(name, email, ip=ip)
        self.assertEqual(r.status, 201, r.text)
        return r.json()["licence"]
