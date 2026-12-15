"""
Settings for the central server, read from environment variables (see `.env.example`).

For local runs a `server/.env` file is read too. A real environment variable always wins over the
file, so a host's settings panel overrides anything left in `.env`. Nothing secret is ever written
in code: the signing key and the admin key only come from the environment.
"""

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional

HERE = Path(__file__).resolve().parent
VERSION = "1.0.0"

_HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")
MAIL_MODES = ("console", "file", "smtp")


class ConfigError(Exception):
    """A setting is missing or wrong. The message says which one and how to fix it."""


@dataclass(frozen=True)
class Settings:
    public_url: str
    signing_key_hex: str
    admin_key: str
    db_path: Path
    host: str
    port: int
    forwarded_allow_ips: str
    allowed_domains: tuple
    mail_mode: str
    outbox_dir: Path
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    smtp_security: str
    smtp_timeout: int
    mail_attempts: int
    mail_retry_delay: int
    mail_from: str
    mail_reply_to: str
    owner_name: str
    require_approval: bool = True


def load_env_file(path: Path, env: Optional[dict] = None) -> None:
    """Read KEY=VALUE lines into the environment, without overwriting anything already set."""
    env = os.environ if env is None else env
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key and key not in env:
            env[key] = value


def _int(env: Mapping[str, str], name: str, default: int) -> int:
    raw = (env.get(name) or "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a whole number, not {raw!r}.")


def _int_between(env: Mapping[str, str], name: str, default: int, low: int, high: int) -> int:
    value = _int(env, name, default)
    if not low <= value <= high:
        raise ConfigError(f"{name} must be between {low} and {high}, not {value}.")
    return value


def from_env(env: Optional[Mapping[str, str]] = None) -> Settings:
    env = os.environ if env is None else env
    get = lambda name, default="": (env.get(name) or default).strip()  # noqa: E731

    key = get("DEN_SIGNING_KEY")
    if not _HEX64.match(key):
        raise ConfigError("DEN_SIGNING_KEY must be set to 64 hex characters (the raw licence signing key). "
                          "For local testing make a throwaway one with: python tools/make_key.py")

    mail_mode = get("MAIL_MODE", "console").lower()
    if mail_mode not in MAIL_MODES:
        raise ConfigError("MAIL_MODE must be 'console', 'file' or 'smtp'.")
    security = get("SMTP_SECURITY", "starttls").lower()
    if security not in ("starttls", "ssl", "none"):
        raise ConfigError("SMTP_SECURITY must be 'starttls', 'ssl' or 'none'.")
    if mail_mode == "smtp" and not (get("SMTP_HOST") and get("MAIL_FROM")):
        raise ConfigError("MAIL_MODE=smtp needs SMTP_HOST and MAIL_FROM.")

    db_path = Path(get("DEN_DB_PATH") or str(HERE / "data" / "den_central.db"))
    domains = tuple(sorted({d.strip().lower().lstrip("@") for d in get("ALLOWED_EMAIL_DOMAINS").split(",")
                            if d.strip()}))
    return Settings(
        public_url=get("DEN_PUBLIC_URL", "http://127.0.0.1:8800").rstrip("/"),
        signing_key_hex=key.lower(),
        admin_key=get("ADMIN_KEY"),
        db_path=db_path,
        host=get("DEN_HOST", "127.0.0.1"),
        port=_int(env, "DEN_PORT", 8800),
        forwarded_allow_ips=get("FORWARDED_ALLOW_IPS", "127.0.0.1"),
        allowed_domains=domains,
        mail_mode=mail_mode,
        outbox_dir=Path(get("MAIL_OUTBOX") or str(db_path.parent / "outbox")),
        smtp_host=get("SMTP_HOST"),
        smtp_port=_int(env, "SMTP_PORT", 465 if security == "ssl" else 587),
        smtp_user=get("SMTP_USER"),
        smtp_password=env.get("SMTP_PASSWORD") or "",
        smtp_security=security,
        smtp_timeout=_int_between(env, "SMTP_TIMEOUT", 10, 1, 60),
        mail_attempts=_int_between(env, "MAIL_ATTEMPTS", 3, 1, 10),
        mail_retry_delay=_int_between(env, "MAIL_RETRY_DELAY", 2, 0, 60),
        mail_from=get("MAIL_FROM", "The Den <den@localhost>"),
        mail_reply_to=get("MAIL_REPLY_TO"),
        owner_name=get("OWNER_NAME", "the person who shared The Den with you"),
        require_approval=get("REQUIRE_APPROVAL", "1").lower() not in ("0", "false", "no", "off"),
    )
