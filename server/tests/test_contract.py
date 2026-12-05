"""Rules every endpoint follows (docs/API_CONTRACT.md section 0), health, the admin page and settings."""

import unittest

import config
from tests.helpers import ServerTest, throwaway_key


class ContractTest(ServerTest):
    def test_unknown_path_and_wrong_method(self):
        r = self.client.get("/nope")
        self.assertEqual(r.status, 404)
        self.assertEqual(r.json()["error"], "not_found")
        r = self.client.get("/v1/signup")
        self.assertEqual(r.status, 405)
        self.assertEqual(r.json()["error"], "method_not_allowed")
        for path in ("/docs", "/openapi.json", "/redoc"):
            self.assertEqual(self.client.get(path).status, 404, path)

    def test_too_large(self):
        r = self.client.post("/v1/signup", raw=b"x" * (64 * 1024 + 1))
        self.assertEqual(r.status, 413)
        self.assertEqual(r.json()["error"], "too_large")
        self.assertIn("message", r.json())

    def test_no_store_on_every_reply(self):
        for r in (self.client.get("/v1/health"), self.client.get("/nope"), self.signup(),
                  self.client.admin("GET", "/v1/admin/users"), self.client.get("/admin")):
            self.assertEqual(r.headers.get("cache-control"), "no-store")

    def test_health(self):
        r = self.client.get("/v1/health")
        self.assertEqual((r.status, r.json()), (200, {"ok": True, "version": config.VERSION}))
        self.app.state.db.close()
        r = self.client.get("/v1/health")
        self.assertEqual((r.status, r.json()), (503, {"ok": False}))
        self.app.state.db.__init__(self.settings.db_path)    # reopen so tearDown can close it

    def test_server_fault_is_500_with_friendly_words(self):
        def boom(*a, **kw):
            raise RuntimeError("disk on fire")
        self.app.state.db.user_by_email = boom
        with self.assertLogs("den-central", level="ERROR") as logs:
            r = self.signup()
        self.assertNotIn("priya", "\n".join(logs.output).lower())
        self.assertEqual(r.status, 500)
        self.assertEqual(r.json(), {"error": "server_error",
                                    "message": "Something went wrong on our side. Please try again in a few minutes."})

    def test_admin_page_loads_without_a_key_and_holds_no_data(self):
        self.signup()
        r = self.client.get("/admin")
        self.assertEqual(r.status, 200)
        self.assertIn("text/html", r.headers["content-type"])
        self.assertIn("Owner sign-in", r.text)
        self.assertNotIn("priya", r.text.lower())
        self.assertNotIn("__NONCE__", r.text)
        csp = r.headers["content-security-policy"]
        self.assertIn("frame-ancestors 'none'", csp)
        self.assertIn("connect-src 'self'", csp)


class SettingsTest(unittest.TestCase):
    def test_signing_key_required(self):
        for bad in ("", "abc", "z" * 64):
            with self.assertRaises(config.ConfigError):
                config.from_env({"DEN_SIGNING_KEY": bad})

    def test_defaults_and_cleanup(self):
        s = config.from_env({"DEN_SIGNING_KEY": throwaway_key(), "DEN_PUBLIC_URL": "https://x.example.com/",
                             "ALLOWED_EMAIL_DOMAINS": " A.com ,, @b.com "})
        self.assertEqual(s.public_url, "https://x.example.com")
        self.assertEqual(s.allowed_domains, ("a.com", "b.com"))
        self.assertEqual(s.mail_mode, "console")
        self.assertEqual((s.mail_attempts, s.mail_retry_delay, s.smtp_timeout), (3, 2, 10))
        self.assertEqual(s.port, 8800)
        self.assertEqual(s.admin_key, "")

    def test_smtp_needs_host_and_sender(self):
        with self.assertRaises(config.ConfigError):
            config.from_env({"DEN_SIGNING_KEY": throwaway_key(), "MAIL_MODE": "smtp"})

    def test_mail_settings_are_checked(self):
        for bad in ({"MAIL_MODE": "carrier-pigeon"}, {"MAIL_ATTEMPTS": "0"}, {"MAIL_ATTEMPTS": "11"},
                    {"MAIL_RETRY_DELAY": "-1"}, {"SMTP_TIMEOUT": "0"}, {"MAIL_ATTEMPTS": "three"}):
            with self.assertRaises(config.ConfigError, msg=bad):
                config.from_env({"DEN_SIGNING_KEY": throwaway_key(), **bad})

    def test_env_file_never_overrides_real_env(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / ".env"
            p.write_text("# comment\nADMIN_KEY='from-file'\nDEN_PORT=9000\n")
            env = {"ADMIN_KEY": "from-env"}
            config.load_env_file(p, env)
            self.assertEqual(env, {"ADMIN_KEY": "from-env", "DEN_PORT": "9000"})

    def test_no_secrets_in_the_code(self):
        from pathlib import Path
        import re
        server = Path(config.HERE)
        for f in list(server.glob("*.py")) + list(server.glob("tools/*.py")):
            text = f.read_text()
            self.assertIsNone(re.search(r"\b[0-9a-f]{64}\b", text), f"{f.name} holds something like a key")
