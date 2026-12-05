"""
The welcome + licence email (words from docs/COPY_SHAREABLE.md section 2), and the senders that
deliver it. MAIL_MODE picks the sender:

  console  prints each email to the server log instead of sending it (the default; local runs)
  file     writes each email to the outbox folder as an .eml file you can open in Mail
  smtp     sends through any mail service's SMTP details (SMTP_* settings)

A send that fails for a temporary reason (mail service busy, connection dropped, timed out) is
tried again, up to MAIL_ATTEMPTS times, waiting MAIL_RETRY_DELAY seconds and then twice as long
each time. A permanent failure (wrong password, address refused) is not retried. Retries never
run past MAX_WAIT seconds in total, so the sign-up screen (which gives up after 30) gets its reply.

Log lines never hold a name, an email address or a licence key. The one exception is console
mode, whose whole job is to show the email in the log; use it only on your own computer.
"""

import html
import logging
import secrets
import smtplib
import socket
import ssl
import time
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid, parseaddr
from string import Template
from typing import Callable, Optional

from config import HERE, Settings

log = logging.getLogger("den-central.mail")

SUBJECT = "Your Den licence"
OPENING_NEW_TEXT = "Welcome to The Den. Your free licence is ready."
OPENING_NEW_HTML = ("Your free licence is ready. The Den switches on by itself after you sign up, "
                    "so you may not need to do anything.")
OPENING_AGAIN = ("You asked for your Den licence again, so here it is. If you didn't ask for this, "
                 "you can ignore this email. Nothing has changed.")

MAX_WAIT = 20   # seconds, all attempts together

# Why a send failed: a short code that is stored (never the mail service's own words, which can
# hold the address) and the plain words the owner sees in the admin reply.
REASONS = {
    "connection": "Couldn't reach the mail service.",
    "timeout": "The mail service took too long to answer.",
    "busy": "The mail service was busy and asked us to try again later.",
    "login": "The mail service didn't accept the username or password.",
    "refused": "The mail service refused this email address.",
    "rejected": "The mail service rejected the email.",
    "config": "The mail settings look wrong.",
    "other": "Something else went wrong while sending.",
}


def first_name(name: str) -> str:
    parts = (name or "").split()
    return parts[0] if parts else "there"


def render(name: str, licence_key: str, owner_name: str, again: bool) -> tuple:
    """(subject, plain text, html) for the licence email."""
    first = first_name(name)
    text = Template((HERE / "templates" / "welcome_licence.txt").read_text(encoding="utf-8")).safe_substitute(
        first_name=first, opening=OPENING_AGAIN if again else OPENING_NEW_TEXT,
        licence_key=licence_key, owner_name=owner_name)
    e = html.escape
    page = Template((HERE / "templates" / "welcome_licence.html").read_text(encoding="utf-8")).safe_substitute(
        preview=e(f"Welcome, {first}. Your free licence is inside. Keep this email safe."),
        headline=e("Here's your Den licence again" if again else f"Welcome to The Den, {first}"),
        opening_html=e(OPENING_AGAIN if again else OPENING_NEW_HTML),
        licence_key=e(licence_key), owner_name=e(owner_name))
    return SUBJECT, text, page


def classify(exc: BaseException) -> tuple:
    """(worth trying again?, reason code) for whatever a sender raised."""
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return False, "login"
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        codes = [code for code, _ in exc.recipients.values()]
        if codes and all(400 <= code < 500 for code in codes):
            return True, "busy"
        return False, "refused"
    if isinstance(exc, smtplib.SMTPServerDisconnected):
        return True, "connection"
    if isinstance(exc, smtplib.SMTPResponseException):     # every reply with a number: 4xx = later, 5xx = no
        code = exc.smtp_code
        if 400 <= code < 500:
            return True, "busy"
        if code < 400:
            return True, "connection"
        return False, "config" if isinstance(exc, smtplib.SMTPSenderRefused) else "rejected"
    if isinstance(exc, smtplib.SMTPNotSupportedError):
        return False, "config"
    if isinstance(exc, smtplib.SMTPException):
        return False, "other"
    if isinstance(exc, ssl.SSLCertVerificationError):
        return False, "config"
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return True, "timeout"
    if isinstance(exc, OSError):                            # refused, reset, DNS hiccup, TLS dropped
        return True, "connection"
    return False, "other"


@dataclass(frozen=True)
class SendResult:
    """What happened to one email. Counts as True when it went out."""
    ok: bool
    attempts: int
    reason: str = ""

    def __bool__(self) -> bool:
        return self.ok


# ---------------------------------------------------------------- senders
# Each sender has one method, send(msg, timeout), which raises if the email didn't go out.

class ConsoleSender:
    """Prints the email (headers and plain text) to the log. Nothing is sent."""
    name = "console"

    def __init__(self, settings: Settings):
        self.s = settings

    def send(self, msg: EmailMessage, timeout: float) -> None:
        body = msg.get_body(("plain",))
        text = body.get_content() if body is not None else ""
        log.info("\n----- EMAIL (console mode, not sent) -----\nFrom: %s\nTo: %s\nSubject: %s\n\n%s"
                 "----- END EMAIL -----", msg["From"], msg["To"], msg["Subject"], text)


class FileSender:
    """Writes each email to the outbox folder as an .eml file."""
    name = "file"

    def __init__(self, settings: Settings):
        self.s = settings

    def send(self, msg: EmailMessage, timeout: float) -> None:
        out = self.s.outbox_dir
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(4)}.eml").write_bytes(bytes(msg))


class SmtpSender:
    """Sends through the mail service set in SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD."""
    name = "smtp"

    def __init__(self, settings: Settings):
        self.s = settings

    def send(self, msg: EmailMessage, timeout: float) -> None:
        s = self.s
        ctx = ssl.create_default_context()
        if s.smtp_security == "ssl":
            conn = smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, timeout=timeout, context=ctx)
        else:
            conn = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=timeout)
        with conn:
            if s.smtp_security == "starttls":
                conn.starttls(context=ctx)
            if s.smtp_user:
                conn.login(s.smtp_user, s.smtp_password)
            conn.send_message(msg, from_addr=parseaddr(s.mail_from)[1] or None)


SENDERS = {"console": ConsoleSender, "file": FileSender, "smtp": SmtpSender}


def make_sender(settings: Settings):
    return SENDERS[settings.mail_mode](settings)


# ---------------------------------------------------------------- the mailer

class Mailer:
    def __init__(self, settings: Settings, sender=None, sleep: Callable[[float], None] = time.sleep,
                 clock: Callable[[], float] = time.monotonic):
        self.s = settings
        self.sender = sender or make_sender(settings)
        self._sleep, self._clock = sleep, clock

    def build(self, name: str, email: str, licence_key: str, again: bool) -> EmailMessage:
        subject, text, page = render(name, licence_key, self.s.owner_name, again)
        sender = parseaddr(self.s.mail_from)[1] or "den@localhost"
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = formataddr(("The Den", sender))
        msg["To"] = formataddr((name, email))
        if self.s.mail_reply_to:
            msg["Reply-To"] = self.s.mail_reply_to
        msg["Date"] = formatdate(localtime=False)
        msg["Message-ID"] = make_msgid(domain=sender.rpartition("@")[2] or "localhost")
        msg.set_content(text)
        msg.add_alternative(page, subtype="html")
        return msg

    def send_licence(self, name: str, email: str, licence_key: str, again: bool = False) -> SendResult:
        """Build the email and send it, trying again on a temporary failure. Never raises."""
        try:
            msg = self.build(name, email, licence_key, again)
        except Exception as e:   # noqa: BLE001
            log.warning("licence email not built (%s)", type(e).__name__)
            return SendResult(False, 0, "other")
        return self.deliver(msg)

    def deliver(self, msg: EmailMessage) -> SendResult:
        deadline = self._clock() + MAX_WAIT
        attempts = self.s.mail_attempts
        attempt = 0
        while True:
            attempt += 1
            timeout = max(1.0, min(float(self.s.smtp_timeout), deadline - self._clock()))
            try:
                self.sender.send(msg, timeout)
            except Exception as e:   # noqa: BLE001 - any failure means "not sent"; the caller records it
                again, reason = classify(e)
                # Only the error type and our code: the mail service's words can carry the address.
                log.warning("licence email attempt %d of %d failed (%s, %s)", attempt, attempts,
                            type(e).__name__, reason)
                delay = self.s.mail_retry_delay * 2 ** (attempt - 1)
                if not again or attempt >= attempts or self._clock() + delay + 1 > deadline:
                    log.warning("licence email not sent after %d attempt(s) (%s)", attempt, reason)
                    return SendResult(False, attempt, reason)
                self._sleep(delay)
                continue
            if attempt > 1:
                log.info("licence email sent on attempt %d", attempt)
            return SendResult(True, attempt)


def mail_warnings(settings: Settings) -> list:
    """Plain warnings to print at start-up, so a forgotten setting doesn't go unnoticed."""
    out = []
    if settings.mail_mode == "console":
        out.append("MAIL_MODE is 'console': licence emails are printed to this log, not sent. "
                   "Set MAIL_MODE=smtp to send real email.")
        if settings.smtp_host:
            out.append("SMTP_HOST is set but MAIL_MODE is 'console', so it isn't used.")
    elif settings.mail_mode == "file":
        out.append(f"MAIL_MODE is 'file': licence emails are written to {settings.outbox_dir}, not sent.")
    return out
