"""modules/signup_license: first-open sign-up -> licence from the central server -> switched on
through den_license. Loads the module file directly with a fake ctx, the real licence engine
(modules/den_license/license.py) with a throwaway key, and a stub sign-up server on 127.0.0.1."""

import importlib.util
import json
import logging
import socket
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


signup = _load("signup_license_module", ROOT / "modules/signup_license/module.py")
lic = _load("signup_license_test_engine", ROOT / "modules/den_license/license.py")

OWNER_KEY = Ed25519PrivateKey.generate()
OWNER_PUB = lic.public_key_b64(OWNER_KEY)


def make_token(key=OWNER_KEY, name="Priya Shah", **extra):
    payload = {"id": "abc123", "name": name, "tools": "*", "issued_at": "2026-11-25T10:00:00Z",
               "expires_at": None, "max_offline_days": 30, "server_url": "", "nonce": "n1", **extra}
    return lic.make_token(key, payload)


class FakeLicense:
    """Stands in for the running den_license Module: same `install` / `client` surface, real engine."""

    def __init__(self, checkin_result=None):
        self.store = {}
        self.client = lic.CheckinClient(self.store.get, self.store.__setitem__)
        self.checkin_result = checkin_result
        self.installed = []

    def install(self, arg_text):
        a = json.loads(arg_text)
        self.installed.append(a)
        self.client.install(a["token"], a["public_key"], a["server_url"])
        if self.checkin_result is not None:                # what the server's check-in said
            st = self.store["license"]
            st["last_result"] = self.checkin_result
            self.store["license"] = st
        return self.client.state()


class FakeCtx:
    def __init__(self, config, dep):
        self.config = {"central_url": "", "public_key": OWNER_PUB, "owner_name": "", "timeout_seconds": 5, **config}
        self.state, self.commands, self.dep = {}, {}, dep
        self.log = logging.getLogger("test.signup_license")

    def get_state(self, key, default=None):
        return json.loads(json.dumps(self.state[key])) if key in self.state else default

    def set_state(self, key, value):
        self.state[key] = json.loads(json.dumps(value))

    def register_command(self, name, fn, description=""):
        self.commands[name] = fn

    def dependency(self, name):
        return self.dep if name == "den_license" else None

    def add_cleanup(self, fn):
        pass


class StubServer:
    """A tiny central server. Set .reply = (code, body) or .reply = "hang"."""

    def __init__(self):
        self.reply, self.requests = (500, {}), []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):  # noqa: N802
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.requests.append((self.path, body))
                if outer.reply == "hang":
                    outer.release.wait(5)
                    return
                code, data = outer.reply
                raw = data if isinstance(data, bytes) else json.dumps(data).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        self.release = threading.Event()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.httpd.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.release.set()
        self.httpd.shutdown()
        self.httpd.server_close()


class SignupLicense(unittest.TestCase):
    def setUp(self):
        self.server = StubServer()
        self.addCleanup(self.server.close)
        self.make()

    def make(self, kind="install", dep="default", **config):
        self.dep = FakeLicense() if dep == "default" else dep
        self.ctx = FakeCtx({"central_url": self.server.url, **config}, self.dep)
        orig = signup._kind
        signup._kind = lambda: kind
        try:
            self.mod = signup.Module()
            self.mod.initialize(self.ctx)
        finally:
            signup._kind = orig

    def run_cmd(self, name, arg=None):
        return self.ctx.commands[name](json.dumps(arg) if arg is not None else "")

    def created(self, token=None):
        self.server.reply = (201, {"status": "created", "email_sent": True,
                                   "licence": {"token": token or make_token(), "public_key": "IGNORED",
                                               "server_url": "https://evil.example"}})

    # -------------------------------------------------------------- waiting for the owner
    def test_signup_waits_then_switches_on_when_approved(self):
        self.server.reply = (202, {"status": "pending", "request_id": "r" * 30, "message": "x"})
        r = self.run_cmd("den-signup", {"name": "Priya Shah", "email": "priya@example.com"})
        self.assertEqual((r["ok"], r["next"], r["status"]), (True, "approval", "waiting"))
        self.assertTrue(self.run_cmd("den-signup-state")["show"])
        self.assertEqual(self.dep.installed, [])
        # still pending
        self.server.reply = (200, {"status": "pending"})
        self.assertEqual(self.run_cmd("den-signup-check")["next"], "approval")
        self.assertEqual(self.server.requests[-1], ("/v1/signup/status", {"request_id": "r" * 30}))
        # approved: the licence is switched on with the baked key
        self.server.reply = (200, {"status": "approved", "licence": {"token": make_token(), "public_key": "IGNORED",
                                                                      "server_url": "https://evil.example"}})
        done = self.run_cmd("den-signup-check")
        self.assertEqual(done["next"], "done", done)
        self.assertEqual(self.dep.installed[0]["public_key"], OWNER_PUB)
        self.assertEqual(self.dep.installed[0]["server_url"], self.server.url)
        saved = self.ctx.state["signup"]
        self.assertEqual(saved["status"], "done")
        self.assertNotIn("request_id", saved)

    def test_rejected_request(self):
        self.server.reply = (202, {"status": "pending", "request_id": "r" * 30})
        self.run_cmd("den-signup", {"name": "Priya Shah", "email": "priya@example.com"})
        self.server.reply = (200, {"status": "rejected"})
        r = self.run_cmd("den-signup-check")
        self.assertEqual((r["ok"], r["next"]), (False, "rejected"))
        self.assertEqual(self.ctx.state["signup"]["status"], "rejected")
        self.assertEqual(self.dep.installed, [])

    def test_offline_while_waiting_keeps_waiting(self):
        self.server.reply = (202, {"status": "pending", "request_id": "r" * 30})
        self.run_cmd("den-signup", {"name": "Priya Shah", "email": "priya@example.com"})
        self.server.reply = (500, {})
        self.assertEqual(self.run_cmd("den-signup-check")["next"], "approval")
        self.assertEqual(self.ctx.state["signup"]["status"], "waiting")

    def test_check_without_a_waiting_request(self):
        r = self.run_cmd("den-signup-check")
        self.assertEqual((r["ok"], r["code"], r["next"]), (False, "lost_request", "paste"))

    def test_checkin_keeps_the_owners_access_rules(self):
        store = {}
        client = lic.CheckinClient(store.get, store.__setitem__)
        client.install(make_token(), OWNER_PUB, "http://127.0.0.1:9")
        st = store["license"]
        st["last_result"] = {"valid": True, "revoked": False, "tools": "*", "modules": ["crm"],
                             "updates": {"mode": "upto", "upto": "2.1.0"}}
        st["last_checkin"] = lic._iso(lic._now())
        store["license"] = st
        state = client.state()
        self.assertEqual((state["status"], state["modules"], state["updates"]),
                         ("ok", ["crm"], {"mode": "upto", "upto": "2.1.0"}))

    # -------------------------------------------------------------- happy path
    def test_fresh_install_shows_the_screen(self):
        st = self.run_cmd("den-signup-state")
        self.assertTrue(st["show"])
        self.assertEqual(st["status"], "needed")
        self.assertEqual(st["licence_status"], "none")
        self.assertTrue(st["configured"])

    def test_signup_receives_stores_and_activates(self):
        self.created()
        r = self.run_cmd("den-signup", {"name": "  Priya   Shah ", "email": " Priya@Example.COM "})
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["next"], "done")
        self.assertEqual(r["message"], "You're all set, Priya! The Den is ready.")
        path, body = self.server.requests[0]
        self.assertEqual(path, "/v1/signup")
        self.assertEqual(body, {"name": "Priya Shah", "email": "priya@example.com"})   # exactly the contract
        # Activated with the BAKED key and our own central url, never the server's.
        self.assertEqual(self.dep.installed[0]["public_key"], OWNER_PUB)
        self.assertEqual(self.dep.installed[0]["server_url"], self.server.url)
        self.assertEqual(self.dep.client.state()["status"], "ok")
        saved = self.ctx.state["signup"]
        self.assertEqual(saved["status"], "done")
        self.assertNotIn("pending_token", saved)
        self.assertFalse(self.run_cmd("den-signup-state")["show"])

    def test_repeat_signup_after_done_does_not_call_server(self):
        self.created()
        self.run_cmd("den-signup", {"name": "Priya", "email": "p@x.com"})
        self.server.requests.clear()
        r = self.run_cmd("den-signup", {"name": "Priya", "email": "p@x.com"})
        self.assertTrue(r["ok"])
        self.assertEqual(r["code"], "already_done")
        self.assertEqual(self.server.requests, [])

    # -------------------------------------------------------------- repeat sign-up on the server
    def test_exists_moves_to_check_email(self):
        self.server.reply = (200, {"status": "exists", "email_sent": True, "message": "x"})
        r = self.run_cmd("den-signup", {"name": "Priya", "email": "p@x.com"})
        self.assertTrue(r["ok"])
        self.assertEqual((r["code"], r["next"]), ("exists", "check_email"))
        self.assertIn("p@x.com", r["message"])
        self.assertEqual(self.ctx.state["signup"]["status"], "sent")
        self.assertEqual(self.dep.installed, [])
        self.assertTrue(self.run_cmd("den-signup-state")["show"])         # still needs the key

    def test_exists_but_email_not_sent_does_not_claim_it_was(self):
        self.server.reply = (200, {"status": "exists", "email_sent": False, "message": "x"})
        r = self.run_cmd("den-signup", {"name": "Priya", "email": "p@x.com"})
        self.assertFalse(r["ok"])
        self.assertEqual((r["code"], r["next"]), ("email_failed", "retry"))
        self.assertIn("couldn't send", r["message"])

    def test_paste_path_after_exists(self):
        self.server.reply = (200, {"status": "exists", "email_sent": True})
        self.run_cmd("den-signup", {"name": "Priya Shah", "email": "p@x.com"})
        token = make_token()
        broken = token[:20] + "\n  " + token[20:60] + " \r\n" + token[60:]  # as an email app wraps it
        r = self.run_cmd("den-signup-paste", {"token": broken})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.dep.installed[0]["token"], token)
        self.assertEqual(self.ctx.state["signup"]["status"], "done")

    # -------------------------------------------------------------- errors
    def test_no_internet(self):
        with socket.socket() as s:                       # a port nobody listens on
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self.make(central_url=f"http://127.0.0.1:{port}")
        r = self.run_cmd("den-signup", {"name": "Priya", "email": "p@x.com"})
        self.assertFalse(r["ok"])
        self.assertEqual((r["code"], r["next"]), ("offline", "retry"))
        self.assertTrue(r["message"].startswith("You're offline."))
        self.assertEqual(self.ctx.state["signup"]["last_error"], r["message"])
        self.assertEqual(self.ctx.state["signup"]["status"], "needed")

    def test_no_answer_in_time(self):
        self.server.reply = "hang"
        self.ctx.config["timeout_seconds"] = 1           # clamped up to 5 s
        r = self.run_cmd("den-signup", {"name": "Priya", "email": "p@x.com"})
        self.assertEqual((r["ok"], r["code"], r["next"]), (False, "timeout", "retry"))
        self.assertTrue(r["message"].startswith("That didn't work."))

    def test_server_errors(self):
        cases = [
            ((500, {"error": "server_error", "message": "Something went wrong on our side."}), "server_error", "retry"),
            ((502, b"<html>Bad gateway</html>"), "server_error", "retry"),
            ((429, {"error": "rate_limited", "message": "Too many tries."}), "rate_limited", "retry"),
            ((400, {"error": "bad_input", "message": "Please enter your name and a valid email address."}), "bad_input", "fix"),
            ((403, {"error": "domain_not_allowed", "message": "Sign-up is only open to acme.com email addresses."}),
             "domain_not_allowed", "fix"),
        ]
        for reply, code, nxt in cases:
            with self.subTest(code=code):
                self.server.reply = reply
                r = self.run_cmd("den-signup", {"name": "Priya", "email": "p@x.com"})
                self.assertFalse(r["ok"])
                self.assertEqual((r["code"], r["next"]), (code, nxt))
                self.assertNotIn("HTTP", r["message"])
                self.assertNotIn("<html>", r["message"])
        self.assertEqual(r["message"], "Sign-up is only open to acme.com email addresses.")  # passed through
        self.assertEqual(r["field"], "email")

    def test_input_checked_before_sending(self):
        for args, code, field in [({"email": "p@x.com"}, "name_empty", "name"),
                                  ({"name": "x" * 81, "email": "p@x.com"}, "name_long", "name"),
                                  ({"name": "Priya"}, "email_empty", "email"),
                                  ({"name": "Priya", "email": "priya@localhost"}, "email_bad", "email"),
                                  ({"name": "Priya", "email": "a b@x.com"}, "email_bad", "email"),
                                  ({"name": "Priya", "email": "a@x..com"}, "email_bad", "email")]:
            r = self.run_cmd("den-signup", args)
            self.assertEqual((r["ok"], r["code"], r["field"]), (False, code, field))
        self.assertEqual(self.ctx.commands["den-signup"]("not json")["code"], "name_empty")
        self.assertEqual(self.server.requests, [])

    # -------------------------------------------------------------- licence problems
    def test_licence_from_another_key_is_refused_and_kept_for_retry(self):
        foreign = make_token(key=Ed25519PrivateKey.generate())
        self.created(token=foreign)
        r = self.run_cmd("den-signup", {"name": "Priya", "email": "p@x.com"})
        self.assertEqual((r["ok"], r["code"], r["next"]), (False, "auto_failed", "paste"))
        self.assertEqual(self.dep.client.state()["status"], "none")
        self.assertEqual(self.ctx.state["signup"]["status"], "sent")
        self.assertEqual(self.ctx.state["signup"]["pending_token"], foreign)
        self.assertEqual(self.run_cmd("den-signup-paste", {"token": foreign})["code"], "token_bad")

    def test_activate_retries_a_received_licence(self):
        self.created()
        self.make(dep=None)                              # den_license not running at sign-up time
        self.created()
        r = self.run_cmd("den-signup", {"name": "Priya", "email": "p@x.com"})
        self.assertEqual(r["code"], "auto_failed")
        state = self.ctx.state
        self.make()                                      # den_license back
        self.ctx.state = state
        self.server.requests.clear()
        r = self.run_cmd("den-signup-activate")
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.server.requests, [])       # no second sign-up
        self.assertEqual(self.run_cmd("den-signup-activate")["code"], "nothing_pending")

    def test_paste_errors(self):
        self.assertEqual(self.run_cmd("den-signup-paste", {"token": "  \n "})["code"], "token_empty")
        self.assertEqual(self.run_cmd("den-signup-paste", {"token": "hello"})["code"], "token_bad")
        self.make(dep=FakeLicense(checkin_result={"revoked": False, "reason": "machine", "valid": False}),
                  owner_name="Tushar")
        r = self.run_cmd("den-signup-paste", {"token": make_token()})
        self.assertEqual(r["code"], "machine")
        self.assertIn("Ask Tushar", r["message"])
        self.make(dep=FakeLicense(checkin_result={"revoked": True, "reason": "revoked", "valid": False}))
        r = self.run_cmd("den-signup-paste", {"token": make_token()})
        self.assertEqual(r["code"], "revoked")
        self.assertIn("the person who shared The Den with you", r["message"])

    # -------------------------------------------------------------- setup and roles
    def test_not_configured_sends_nothing(self):
        for cfg in ({"central_url": ""}, {"public_key": ""}, {"public_key": "bm90IGEga2V5"},
                    {"central_url": "http://den.example.com"}, {"central_url": "ftp://x"}):
            self.make(**cfg)
            self.assertFalse(self.run_cmd("den-signup-state")["configured"])
            r = self.run_cmd("den-signup", {"name": "Priya", "email": "p@x.com"})
            self.assertEqual(r["code"], "not_configured")
        self.assertEqual(self.server.requests, [])
        self.assertEqual(signup.check_central_url("https://den.example.com/"), "https://den.example.com")

    def test_owner_den_never_shows_or_signs_up(self):
        self.make(kind="source")
        self.assertEqual(set(self.ctx.commands), {"den-signup-state"})
        self.assertFalse(self.run_cmd("den-signup-state")["show"])
        self.assertEqual(self.mod.signup(json.dumps({"name": "a", "email": "a@b.co"}))["code"], "owner_den")

    def test_double_click_is_refused_while_busy(self):
        self.mod._busy.acquire()
        try:
            r = self.run_cmd("den-signup", {"name": "Priya", "email": "p@x.com"})
        finally:
            self.mod._busy.release()
        self.assertEqual((r["code"], r["next"]), ("busy", "wait"))
        self.assertEqual(self.server.requests, [])


if __name__ == "__main__":
    unittest.main()
