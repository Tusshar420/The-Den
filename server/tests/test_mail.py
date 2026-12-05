"""Email senders, retries on temporary failures, and the owner's list of emails that didn't go out.

No real email is sent: SMTP is replaced by a pretend mail service, and nothing touches the network.
"""

import smtplib
import socket
import ssl
import unittest
from unittest import mock

import config
import mail
from mail import ConsoleSender, FileSender, Mailer, SmtpSender, classify
from tests.helpers import ServerTest, throwaway_key


def settings(**extra):
    return config.from_env({"DEN_SIGNING_KEY": throwaway_key(), **extra})


class ScriptedSender:
    """Fails with each listed error in turn, then succeeds. Records every timeout it was given."""
    name = "scripted"

    def __init__(self, *errors):
        self.errors, self.timeouts, self.sent = list(errors), [], []

    def send(self, msg, timeout):
        self.timeouts.append(timeout)
        if self.errors:
            raise self.errors.pop(0)
        self.sent.append(msg)


class Clock:
    def __init__(self):
        self.now, self.slept = 1000.0, []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def mailer_with(sender, **env):
    clock = Clock()
    return Mailer(settings(**env), sender=sender, sleep=clock.sleep, clock=clock), clock


class ClassifyTest(unittest.TestCase):
    def test_temporary_and_permanent(self):
        cases = [
            (ConnectionRefusedError(), (True, "connection")),
            (socket.gaierror(), (True, "connection")),
            (socket.timeout(), (True, "timeout")),
            (smtplib.SMTPServerDisconnected(), (True, "connection")),
            (smtplib.SMTPConnectError(421, b"busy"), (True, "busy")),
            (smtplib.SMTPDataError(451, b"try later"), (True, "busy")),
            (smtplib.SMTPRecipientsRefused({"a@b.co": (450, b"later")}), (True, "busy")),
            (smtplib.SMTPRecipientsRefused({"a@b.co": (550, b"no such user")}), (False, "refused")),
            (smtplib.SMTPAuthenticationError(535, b"bad password"), (False, "login")),
            (smtplib.SMTPSenderRefused(553, b"not yours", "den@x.co"), (False, "config")),
            (smtplib.SMTPDataError(554, b"spam"), (False, "rejected")),
            (smtplib.SMTPNotSupportedError(), (False, "config")),
            (ssl.SSLCertVerificationError(), (False, "config")),
            (ValueError("template broke"), (False, "other")),
        ]
        for exc, want in cases:
            self.assertEqual(classify(exc), want, type(exc).__name__)
        for _, (_, reason) in cases:
            self.assertIn(reason, mail.REASONS)


class RetryTest(unittest.TestCase):
    def test_temporary_failure_is_retried_and_then_sent(self):
        sender = ScriptedSender(smtplib.SMTPServerDisconnected())
        m, clock = mailer_with(sender)
        with self.assertLogs("den-central.mail", level="INFO") as logs:
            result = m.send_licence("Priya Shah", "priya@example.com", "KEY")
        self.assertIn("sent on attempt 2", "\n".join(logs.output))
        self.assertTrue(result)
        self.assertEqual((result.attempts, clock.slept, len(sender.sent)), (2, [2], 1))

    def test_gives_up_after_the_set_number_of_attempts_waiting_longer_each_time(self):
        sender = ScriptedSender(*[ConnectionRefusedError() for _ in range(5)])
        m, clock = mailer_with(sender, MAIL_ATTEMPTS="3")
        with self.assertLogs("den-central.mail", level="WARNING"):
            result = m.send_licence("Priya Shah", "priya@example.com", "KEY")
        self.assertFalse(result)
        self.assertEqual((result.attempts, result.reason), (3, "connection"))
        self.assertEqual(clock.slept, [2, 4])

    def test_permanent_failure_is_not_retried(self):
        sender = ScriptedSender(smtplib.SMTPAuthenticationError(535, b"no"))
        m, clock = mailer_with(sender)
        with self.assertLogs("den-central.mail", level="WARNING"):
            result = m.send_licence("Priya Shah", "priya@example.com", "KEY")
        self.assertEqual((result.ok, result.attempts, result.reason, clock.slept), (False, 1, "login", []))

    def test_retries_stop_before_the_sign_up_screen_gives_up(self):
        sender = ScriptedSender(*[socket.timeout() for _ in range(10)])
        m, clock = mailer_with(sender, MAIL_ATTEMPTS="10", MAIL_RETRY_DELAY="5")
        with self.assertLogs("den-central.mail", level="WARNING"):
            result = m.send_licence("Priya Shah", "priya@example.com", "KEY")
        self.assertFalse(result)
        self.assertLessEqual(sum(clock.slept), mail.MAX_WAIT)
        self.assertLess(result.attempts, 10)
        self.assertTrue(all(t <= 10 for t in sender.timeouts))

    def test_one_attempt_means_no_retry(self):
        sender = ScriptedSender(ConnectionRefusedError())
        m, clock = mailer_with(sender, MAIL_ATTEMPTS="1")
        with self.assertLogs("den-central.mail", level="WARNING"):
            self.assertEqual(m.send_licence("P", "p@example.com", "KEY").attempts, 1)
        self.assertEqual(clock.slept, [])

    def test_a_broken_template_is_reported_not_raised(self):
        m, _ = mailer_with(ScriptedSender())
        with mock.patch("mail.render", side_effect=FileNotFoundError()), \
                self.assertLogs("den-central.mail", level="WARNING"):
            result = m.send_licence("P", "p@example.com", "KEY")
        self.assertEqual((result.ok, result.reason), (False, "other"))

    def test_log_lines_hold_no_address_name_or_key(self):
        sender = ScriptedSender(smtplib.SMTPRecipientsRefused({"priya@example.com": (550, b"priya@example.com unknown")}))
        m, _ = mailer_with(sender)
        with self.assertLogs("den-central.mail", level="WARNING") as logs:
            m.send_licence("Priya Shah", "priya@example.com", "SECRET-LICENCE-KEY")
        joined = "\n".join(logs.output).lower()
        for secret in ("priya", "secret-licence-key"):
            self.assertNotIn(secret, joined)


class SenderTest(unittest.TestCase):
    def test_default_sender_is_console(self):
        self.assertIsInstance(Mailer(settings()).sender, ConsoleSender)
        self.assertIsInstance(Mailer(settings(MAIL_MODE="file")).sender, FileSender)
        smtp = settings(MAIL_MODE="smtp", SMTP_HOST="smtp.example.com", MAIL_FROM="den@example.com")
        self.assertIsInstance(Mailer(smtp).sender, SmtpSender)

    def test_console_prints_the_email_to_the_log(self):
        m = Mailer(settings())
        with self.assertLogs("den-central.mail", level="INFO") as logs:
            self.assertTrue(m.send_licence("Priya Shah", "priya@example.com", "THE-LICENCE-KEY"))
        out = "\n".join(logs.output)
        self.assertIn("console mode, not sent", out)
        self.assertIn("To: Priya Shah <priya@example.com>", out)
        self.assertIn("Subject: Your Den licence", out)
        self.assertIn("Hi Priya,", out)
        self.assertIn("THE-LICENCE-KEY", out)

    def _smtp_settings(self, **extra):
        return settings(MAIL_MODE="smtp", SMTP_HOST="smtp.example.com", SMTP_USER="den-user",
                        SMTP_PASSWORD="pw", MAIL_FROM="The Den <den@example.com>", **extra)

    def test_smtp_uses_the_settings(self):
        with mock.patch("mail.smtplib.SMTP") as smtp:
            conn = smtp.return_value
            result = Mailer(self._smtp_settings()).send_licence("Priya Shah", "priya@example.com", "KEY")
        self.assertTrue(result)
        smtp.assert_called_once_with("smtp.example.com", 587, timeout=10.0)
        conn.starttls.assert_called_once()
        conn.login.assert_called_once_with("den-user", "pw")
        msg = conn.send_message.call_args[0][0]
        self.assertEqual(msg["To"], "Priya Shah <priya@example.com>")
        self.assertEqual(conn.send_message.call_args[1], {"from_addr": "den@example.com"})

    def test_smtp_ssl_port(self):
        with mock.patch("mail.smtplib.SMTP_SSL") as smtp_ssl:
            Mailer(self._smtp_settings(SMTP_SECURITY="ssl")).send_licence("P", "p@example.com", "KEY")
        self.assertEqual(smtp_ssl.call_args[0], ("smtp.example.com", 465))

    def test_smtp_busy_then_ok(self):
        clock = Clock()
        with mock.patch("mail.smtplib.SMTP") as smtp:
            conn = smtp.return_value
            conn.send_message.side_effect = [smtplib.SMTPDataError(451, b"later"), {}]
            with self.assertLogs("den-central.mail", level="WARNING"):
                result = Mailer(self._smtp_settings(), sleep=clock.sleep, clock=clock).send_licence(
                    "P", "p@example.com", "KEY")
        self.assertEqual((result.ok, result.attempts, smtp.call_count), (True, 2, 2))

    def test_warnings_at_start_up(self):
        self.assertIn("not sent", mail.mail_warnings(settings())[0])
        self.assertEqual(len(mail.mail_warnings(settings(SMTP_HOST="smtp.example.com"))), 2)
        smtp = settings(MAIL_MODE="smtp", SMTP_HOST="smtp.example.com", MAIL_FROM="den@example.com")
        self.assertEqual(mail.mail_warnings(smtp), [])


class FailureRecordTest(ServerTest):
    """Through the real app: failed sends are saved and shown to the owner, nothing private is kept."""

    def failures(self, **kw):
        r = self.client.admin("GET", "/v1/admin/email-failures", **kw)
        self.assertEqual(r.status, 200, r.text)
        return r.json()

    def test_nothing_failed(self):
        self.signup()
        self.assertEqual(self.failures(), {"failures": [], "open": 0})

    def test_failed_send_is_recorded_and_shown_to_the_owner(self):
        self.mailer.fail = True
        token = self.signup().json()["licence"]["token"]
        body = self.failures()
        self.assertEqual(body["open"], 1)
        f = body["failures"][0]
        user = self.app.state.db.user_by_email("priya@example.com")
        self.assertEqual({k: f[k] for k in ("user_id", "name", "email", "kind", "reason", "attempts", "resolved_at")},
                         {"user_id": user["id"], "name": "Priya Shah", "email": "priya@example.com",
                          "kind": "welcome_licence", "reason": "connection", "attempts": 3, "resolved_at": None})
        self.assertEqual(f["message"], "Couldn't reach the mail service.")
        self.assertRegex(f["failed_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

        # Only codes are stored: no address, no licence, no email text.
        self.app.state.db._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        rows = self.app.state.db._conn.execute("SELECT * FROM mail_failures").fetchall()
        stored = " ".join(str(v) for r in rows for v in tuple(r))
        for secret in ("priya", token, "Your Den licence"):
            self.assertNotIn(secret, stored)

    def test_a_later_successful_send_settles_the_failure(self):
        self.mailer.fail = True
        self.signup()
        self.signup(ip="10.60.0.1")                     # second try also fails
        body = self.failures()
        self.assertEqual(body["open"], 2)
        self.assertEqual([f["kind"] for f in body["failures"]], ["licence_again", "welcome_licence"])
        self.mailer.fail = False
        r = self.signup(ip="10.60.0.2")
        self.assertTrue(r.json()["email_sent"])
        body = self.failures()
        self.assertEqual(body["open"], 0)
        self.assertTrue(all(f["resolved_at"] for f in body["failures"]))

    def test_needs_the_admin_key(self):
        r = self.client.get("/v1/admin/email-failures", ip="10.61.0.1")
        self.assertEqual(r.status, 401)
        r = self.client.admin("GET", "/v1/admin/email-failures", key="wrong", ip="10.61.0.2")
        self.assertEqual(r.status, 401)

    def test_a_database_hiccup_while_recording_does_not_lose_the_licence(self):
        self.mailer.fail = True
        self.app.state.db.add_mail_failure = mock.Mock(side_effect=RuntimeError("disk full"))
        with self.assertLogs("den-central", level="ERROR"):
            r = self.signup()
        self.assertEqual(r.status, 201)
        self.assertIn("token", r.json()["licence"])
        self.assertFalse(r.json()["email_sent"])


class ConsoleModeAppTest(ServerTest):
    """The whole sign-up with the default console sender."""
    use_real_mailer = True
    env = {"MAIL_MODE": "console"}

    def test_signup_prints_the_email(self):
        with self.assertLogs("den-central.mail", level="INFO") as logs:
            r = self.signup()
        self.assertEqual(r.status, 201)
        self.assertTrue(r.json()["email_sent"])
        self.assertIn(r.json()["licence"]["token"], "\n".join(logs.output))
        self.assertFalse((self.tmp / "outbox").exists())


if __name__ == "__main__":
    unittest.main()
