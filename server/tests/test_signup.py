import license as engine
from tests.helpers import ServerTest


class SignupTest(ServerTest):
    def test_new_user_gets_a_working_licence_and_one_email(self):
        r = self.signup("  Priya   Shah ", "  Priya@Example.COM ")
        self.assertEqual(r.status, 201, r.text)
        body = r.json()
        self.assertEqual(body["status"], "created")
        self.assertTrue(body["email_sent"])
        lic = body["licence"]
        self.assertEqual(lic["server_url"], "https://den.example.com")
        data = engine.read_token(lic["token"])
        engine.verify_token(lic["public_key"], data)          # signed by our key
        self.assertEqual(data["name"], "Priya Shah")
        self.assertEqual(data["tools"], "*")
        self.assertEqual(data["max_offline_days"], 365)
        self.assertIsNone(data["expires_at"])
        self.assertEqual(data["server_url"], "https://den.example.com")

        user = self.app.state.db.user_by_email("priya@example.com")
        self.assertEqual(user["name"], "Priya Shah")
        self.assertEqual(user["licence_id"], data["id"])
        self.assertRegex(user["joined_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

        self.assertEqual(len(self.mailer.sent), 1)
        self.assertEqual(self.mailer.sent[0]["token"], lic["token"])
        self.assertFalse(self.mailer.sent[0]["again"])

    def test_repeat_signup_resends_the_same_licence_by_email_only(self):
        first = self.signup().json()["licence"]["token"]
        r = self.signup("Someone Else", "PRIYA@example.com")
        self.assertEqual(r.status, 200, r.text)
        body = r.json()
        self.assertEqual(body, {"status": "exists", "email_sent": True,
                                "message": "You're already signed up. We've emailed your licence again."})
        self.assertNotIn("licence", body)
        self.assertEqual(len(self.app.state.db.users()), 1)            # no second user
        self.assertEqual(len(self.app.state.licensing.records()), 1)   # no second licence
        again = self.mailer.sent[-1]
        self.assertTrue(again["again"])
        self.assertEqual(again["token"], first)                        # the very same token
        self.assertEqual(again["name"], "Priya Shah")                  # the stored name, not the new one

    def test_bad_input_is_refused(self):
        cases = [
            {"name": "", "email": "a@b.co"},
            {"name": "   ", "email": "a@b.co"},
            {"name": "x" * 81, "email": "a@b.co"},
            {"name": "A", "email": "not-an-email"},
            {"name": "A", "email": "a@nodot"},
            {"name": "A", "email": "a b@c.de"},
            {"name": "A", "email": "a@@c.de"},
            {"name": "A", "email": "a@c..de"},
            {"name": "A", "email": "a@.c.de"},
            {"name": "A", "email": "a<x>@c.de"},
            {"name": "A", "email": ("x" * 250) + "@c.de"},
            {"name": "A\u0000B", "email": "a@c.de"},
            {"name": 5, "email": "a@c.de"},
            {"name": "A", "email": None},
            {"name": "A"},
            {"name": "A", "email": "a@c.de", "admin": True},     # extra field
            [],
            "text",
        ]
        for i, body in enumerate(cases):
            r = self.client.post("/v1/signup", body, ip=f"10.1.0.{i}")
            self.assertEqual(r.status, 400, f"{body!r}: {r.text}")
            self.assertEqual(r.json(), {"error": "bad_input",
                                        "message": "Please enter your name and a valid email address."})
        self.assertEqual(self.app.state.db.users(), [])

    def test_name_of_80_characters_is_fine(self):
        r = self.signup("x" * 80, "long@example.com")
        self.assertEqual(r.status, 201)

    def test_not_json_is_refused(self):
        for raw, ctype in ((b"{not json", "application/json"),
                           (b'{"name":"A","email":"a@c.de"}', "text/plain"),
                           (b'{"name":"A","name":"B","email":"a@c.de"}', "application/json")):
            r = self.client.post("/v1/signup", raw=raw, content_type=ctype, ip="10.2.0.1")
            self.assertEqual(r.status, 400, raw)
        r = self.client.post("/v1/signup", raw=b"", ip="10.2.0.2")
        self.assertEqual(r.status, 400)

    def test_rate_limit_five_per_ip_per_hour(self):
        for i in range(5):
            self.assertEqual(self.signup(f"P {i}", f"p{i}@example.com", ip="10.3.0.1").status, 201)
        r = self.signup("P 6", "p6@example.com", ip="10.3.0.1")
        self.assertEqual(r.status, 429)
        self.assertEqual(r.json(), {"error": "rate_limited", "message": "Too many tries. Please wait a few minutes."})
        self.assertEqual(self.signup("Q", "q@example.com", ip="10.3.0.2").status, 201)   # other IP is fine

    def test_resending_to_one_address_is_limited(self):
        self.signup()
        for i in range(3):
            self.assertEqual(self.signup(ip=f"10.4.0.{i}").status, 200)
        self.assertEqual(self.signup(ip="10.4.0.99").status, 429)

    def test_email_failure_still_saves_and_returns_the_licence(self):
        self.app.state.mailer.fail = True
        r = self.signup()
        self.assertEqual(r.status, 201)
        body = r.json()
        self.assertFalse(body["email_sent"])
        self.assertIn("token", body["licence"])
        self.assertIsNotNone(self.app.state.db.user_by_email("priya@example.com"))
        r = self.signup(ip="10.5.0.1")
        self.assertEqual(r.status, 200)
        self.assertFalse(r.json()["email_sent"])


class DomainTest(ServerTest):
    env = {"ALLOWED_EMAIL_DOMAINS": "Company.com, @lawaccounting.com"}

    def test_only_listed_domains(self):
        r = self.signup("A", "a@gmail.com")
        self.assertEqual(r.status, 403)
        self.assertEqual(r.json()["error"], "domain_not_allowed")
        self.assertIn("@company.com", r.json()["message"])
        self.assertEqual(self.signup("A", "a@COMPANY.com", ip="10.6.0.1").status, 201)
        self.assertEqual(self.signup("B", "b@lawaccounting.com", ip="10.6.0.2").status, 201)


class RealMailerFileTest(ServerTest):
    use_real_mailer = True

    def test_email_written_to_outbox_with_the_right_words(self):
        r = self.signup("Priya Shah", "priya@example.com")
        self.assertTrue(r.json()["email_sent"])
        token = r.json()["licence"]["token"]
        files = list((self.tmp / "outbox").glob("*.eml"))
        self.assertEqual(len(files), 1)
        raw = files[0].read_bytes().decode()
        self.assertIn("Subject: Your Den licence", raw)
        self.assertIn("From: The Den <", raw)
        self.assertIn("To: Priya Shah <priya@example.com>", raw)

        import email
        from email import policy
        msg = email.message_from_bytes(files[0].read_bytes(), policy=policy.default)
        text = msg.get_body(("plain",)).get_content()
        page = msg.get_body(("html",)).get_content()
        self.assertIn("Hi Priya,", text)
        self.assertIn(token, text)
        self.assertIn(token, page)
        self.assertIn("Welcome to The Den, Priya", page)

        self.signup("Priya Shah", "priya@example.com", ip="10.7.0.1")
        files = sorted((self.tmp / "outbox").glob("*.eml"))
        self.assertEqual(len(files), 2)
        bodies = [email.message_from_bytes(f.read_bytes(), policy=policy.default) for f in files]
        again = [m for m in bodies if "your Den licence again" in m.get_body(("html",)).get_content()]
        self.assertEqual(len(again), 1)
        self.assertIn(token, again[0].get_body(("plain",)).get_content())

    def test_name_is_escaped_in_the_html_email(self):
        self.signup("<b>Evil</b> Person", "evil@example.com")
        f = next((self.tmp / "outbox").glob("*.eml"))
        import email
        from email import policy
        page = email.message_from_bytes(f.read_bytes(), policy=policy.default).get_body(("html",)).get_content()
        self.assertNotIn("<b>Evil</b>", page)
        self.assertIn("&lt;b&gt;Evil&lt;/b&gt;", page)


class SmtpFailureTest(ServerTest):
    """A real mailer pointed at a mail service that isn't there."""
    use_real_mailer = True
    env = {"MAIL_MODE": "smtp", "SMTP_HOST": "127.0.0.1", "SMTP_PORT": "1", "MAIL_FROM": "The Den <den@example.com>",
           "MAIL_RETRY_DELAY": "0"}

    def test_failure_is_logged_without_the_address(self):
        with self.assertLogs("den-central.mail", level="WARNING") as logs:
            r = self.signup("Priya Shah", "priya@example.com")
        self.assertEqual(r.status, 201)
        self.assertFalse(r.json()["email_sent"])
        joined = "\n".join(logs.output)
        self.assertNotIn("priya", joined.lower())
        self.assertNotIn(r.json()["licence"]["token"], joined)
        self.assertIn("attempt 3 of 3", joined)                 # nothing listening counts as temporary
        failure = self.app.state.db.mail_failures()[0]
        self.assertEqual((failure["reason"], failure["attempts"]), ("connection", 3))
