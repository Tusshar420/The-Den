"""modules/colleagues: the owner's Colleagues page backend, against a stub central server."""

import importlib.util
import json
import logging
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("colleagues_module", ROOT / "modules/colleagues/module.py")
col = importlib.util.module_from_spec(spec)
spec.loader.exec_module(col)


class Ctx:
    def __init__(self):
        self.config, self.state, self.commands = {"timeout_seconds": 5}, {}, {}
        self.log = logging.getLogger("test.colleagues")

    def get_state(self, k, d=None):
        return json.loads(json.dumps(self.state[k])) if k in self.state else d

    def set_state(self, k, v):
        self.state[k] = json.loads(json.dumps(v))

    def register_command(self, name, fn, description=""):
        self.commands[name] = fn

    def dependency(self, name):
        return None


class Stub:
    def __init__(self):
        self.seen, self.replies = [], {}
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _go(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n)) if n else None
                outer.seen.append((self.command, self.path, self.headers.get("Authorization"), body))
                code, data = outer.replies.get((self.command, self.path), (200, {"ok": True}))
                raw = json.dumps(data).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            do_GET = do_POST = _go

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class Colleagues(unittest.TestCase):
    def setUp(self):
        self.stub = Stub()
        self.addCleanup(self.stub.close)
        self.ctx = Ctx()
        col.Module().initialize(self.ctx)
        self.run_cmd = lambda n, a=None: self.ctx.commands[n](json.dumps(a) if a is not None else "")

    def configure(self):
        return self.run_cmd("colleagues-config", {"url": self.stub.url, "key": "secret-admin-key"})

    def test_nothing_works_before_setup(self):
        r = self.run_cmd("colleagues-list")
        self.assertFalse(r["ok"])
        self.assertTrue(r["setup"])
        self.assertEqual(self.stub.seen, [])

    def test_config_never_returns_the_key(self):
        r = self.configure()
        self.assertEqual((r["ok"], r["configured"], r["has_key"]), (True, True, True))
        self.assertNotIn("secret-admin-key", json.dumps(self.run_cmd("colleagues-config")))

    def test_bad_addresses_are_refused(self):
        for url in ("ftp://x.com", "http://example.com", "https://user:pw@x.com", "nonsense", "https://x.com?a=1"):
            self.assertFalse(self.run_cmd("colleagues-config", {"url": url, "key": "k"})["ok"], url)
        for url in ("https://den.example.com", "http://127.0.0.1:8800", "http://100.72.208.3:8800", "http://192.168.1.5:8800"):
            self.assertTrue(self.run_cmd("colleagues-config", {"url": url, "key": "k"})["ok"], url)

    def test_list_counts_waiting_people_and_sends_the_key(self):
        self.configure()
        self.stub.replies[("GET", "/v1/admin/users")] = (200, {"users": [{"id": 1, "status": "pending"}, {"id": 2, "status": "approved"}]})
        r = self.run_cmd("colleagues-list")
        self.assertEqual((r["ok"], r["pending"]), (True, 1))
        self.assertEqual(self.stub.seen[-1][2], "Bearer secret-admin-key")

    def test_approve_reject_and_access_go_to_the_right_calls(self):
        self.configure()
        self.run_cmd("colleagues-approve", {"id": 5})
        self.run_cmd("colleagues-reject", {"id": 6})
        self.run_cmd("colleagues-access", {"id": 5, "modules": ["crm"], "updates": {"mode": "none"}, "junk": 1})
        calls = [(m, p, b) for m, p, _, b in self.stub.seen]
        self.assertIn(("POST", "/v1/admin/users/5/approve", {}), calls)
        self.assertIn(("POST", "/v1/admin/users/6/reject", {}), calls)
        self.assertIn(("POST", "/v1/admin/users/5/access", {"modules": ["crm"], "updates": {"mode": "none"}}), calls)

    def test_a_bad_person_id_sends_nothing(self):
        self.configure()
        for bad in ({}, {"id": "5"}, {"id": 0}, {"id": True}, {"id": "5/../../x"}):
            self.assertFalse(self.run_cmd("colleagues-approve", bad)["ok"], bad)
        self.assertEqual(self.stub.seen, [])

    def test_wrong_key_says_so_in_plain_words(self):
        self.configure()
        self.stub.replies[("GET", "/v1/admin/users")] = (401, {"message": "Admin key missing or wrong."})
        self.assertIn("admin key was refused", self.run_cmd("colleagues-list")["error"])

    def test_server_down(self):
        self.run_cmd("colleagues-config", {"url": "http://127.0.0.1:9", "key": "k"})
        r = self.run_cmd("colleagues-list")
        self.assertFalse(r["ok"])
        self.assertTrue(r["offline"])

    def test_catalog_hides_the_modules_a_colleague_must_keep(self):
        names = {m["name"] for m in self.run_cmd("colleagues-catalog")["modules"]}
        self.assertIn("agents_hub", names)
        self.assertTrue(names.isdisjoint({"den_license", "signup_license", "den_updates", "colleagues", "access_control"}))


if __name__ == "__main__":
    unittest.main()
