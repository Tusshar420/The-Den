"""
The sign-in helpers ("CLIs") the plan_logins module drives, one class per provider.

Each provider is a free command-line program made by the AI company itself. You sign in to it
with your normal account (ChatGPT, Google), and it then runs on that account's plan instead of
a paid API key. Every signed-in account gets its own folder (its "home"), so several accounts
of the same provider sit side by side without mixing their logins.

To add another provider later: write one more class like ChatGPT / Gemini below (install
package, how to sign in, how to ask a question) and list it in SPECS. Nothing else changes.

Stdlib only, no Den imports - module.py wires these into the Den.
"""

from __future__ import annotations

import base64
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional

ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b[()][A-Z0-9]")
EXTRA_PATH = ["/opt/homebrew/bin", "/usr/local/bin", str(Path.home() / ".npm-global" / "bin"),
              str(Path.home() / "AppData" / "Roaming" / "npm")]


class CliError(Exception):
    """A problem with a plain-words message. limited=True: the plan's usage limit was hit."""

    def __init__(self, msg: str, limited: bool = False, retry_after: Optional[int] = None, login_bad: bool = False):
        super().__init__(msg)
        self.limited, self.retry_after, self.login_bad = limited, retry_after, login_bad


def clean(text: str) -> str:
    return ANSI.sub("", text or "").replace("\r", "")


def search_path() -> str:
    parts = os.environ.get("PATH", "").split(os.pathsep)
    return os.pathsep.join(parts + [p for p in EXTRA_PATH if p not in parts])


def find_bin(name: str) -> Optional[str]:
    return shutil.which(name, path=search_path())


def base_env(extra: dict[str, str]) -> dict[str, str]:
    env = dict(os.environ)
    env["PATH"] = search_path()
    for k in ("OPENAI_API_KEY", "CODEX_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        env.pop(k, None)   # never let a paid key sneak in: these runs are meant to use the plan
    env.update(extra)
    return env


def retry_seconds(text: str, default: int = 1800) -> int:
    """'try again in 2 hours 5 minutes' -> seconds; else the default."""
    total, low = 0, text.lower()
    for n, unit in re.findall(r"(\d+)\s*(day|hour|hr|minute|min|second|sec)", low):
        total += int(n) * {"day": 86400, "hour": 3600, "hr": 3600, "minute": 60, "min": 60, "second": 1, "sec": 1}[unit]
    return max(60, min(total, 7 * 86400)) if total else default


def jwt_claims(token: str) -> dict[str, Any]:
    try:
        part = token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except Exception:
        return {}


def prompt_text(messages: list[dict[str, Any]], instructions: Optional[str]) -> str:
    parts = []
    if instructions:
        parts.append("Instructions:\n" + instructions)
    if len(messages) == 1:
        parts.append(str(messages[0].get("content") or ""))
    else:
        for m in messages:
            parts.append(("Owner" if m.get("role") == "user" else "You") + ":\n" + str(m.get("content") or ""))
    return "\n\n".join(parts)


def kill_tree(proc: subprocess.Popen) -> None:
    try:
        if os.name == "posix":
            os.killpg(proc.pid, signal.SIGTERM)
        else:
            proc.terminate()
    except Exception:
        pass
    try:
        proc.wait(timeout=5)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def run(cmd: list[str], env: dict[str, str], cwd: Path, timeout: int) -> subprocess.CompletedProcess:
    cwd.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(cmd, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, start_new_session=(os.name == "posix"))
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        raise CliError("It took too long to answer", limited=True, retry_after=60)
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


# ------------------------------------------------------------------ sign-in sessions

class Login:
    """One sign-in in progress. The page polls it: waiting -> (need_code) -> done / failed."""

    def __init__(self, spec: "Spec", home: Path, label: str):
        self.spec, self.home, self.label = spec, home, label
        self.status, self.url, self.code, self.error = "starting", "", "", ""
        self.started = time.time()
        self.proc: Optional[subprocess.Popen] = None
        self.master: Optional[int] = None
        self._code_in: Optional[str] = None
        self.on_done: Optional[Callable[["Login"], None]] = None

    def public(self) -> dict[str, Any]:
        return {"provider": self.spec.id, "status": self.status, "url": self.url, "code": self.code,
                "error": self.error, "label": self.label, "asks_for_code": self.spec.login_kind == "paste"}

    def send_code(self, code: str) -> None:
        self._code_in = code.strip()

    def cancel(self) -> None:
        if self.proc:
            kill_tree(self.proc)
        self.finish(False, "Cancelled")

    def finish(self, ok: bool, error: str = "") -> None:
        if self.status in ("done", "failed"):
            return
        self.status, self.error = ("done", "") if ok else ("failed", error or "The sign-in didn't finish")
        if self.on_done:
            try:
                self.on_done(self)
            except Exception:
                pass


# ------------------------------------------------------------------ providers

class Spec:
    id = ""
    label = ""                # what the owner sees
    company = ""
    npm = ""                  # npm package that installs the helper
    binary = ""
    login_kind = "device"     # device: show a link + code; paste: show a link, owner pastes back a code
    can_draw = False
    plan_note = ""

    def bin(self) -> Optional[str]:
        return find_bin(self.binary)

    def env(self, home: Path) -> dict[str, str]:
        raise NotImplementedError

    def signed_in(self, home: Path) -> bool:
        raise NotImplementedError

    def who(self, home: Path) -> dict[str, Any]:
        return {}

    def start_login(self, login: Login) -> None:
        raise NotImplementedError

    def ask(self, home: Path, model: Optional[str], prompt: str, timeout: int, work: Path) -> tuple[str, Optional[int], Optional[int]]:
        raise NotImplementedError

    def draw(self, home: Path, model: Optional[str], prompt: str, timeout: int, work: Path) -> tuple[bytes, str]:
        raise CliError(f"{self.label} can't make pictures here")


LIMIT_WORDS = ("usage limit", "rate limit", "limit reached", "quota", "resource_exhausted", "too many requests",
               "429", "try again in", "exceeded")
LOGIN_WORDS = ("not logged in", "login", "unauthorized", "401", "token expired", "refresh token",
               "sign in again", "re-authenticate", "invalid_grant")


def _classify(detail: str, who: str) -> CliError:
    low = detail.lower()
    if any(w in low for w in LIMIT_WORDS):
        return CliError(f"{who} plan limit reached: {detail[-300:]}", limited=True, retry_after=retry_seconds(detail))
    if any(w in low for w in LOGIN_WORDS):
        return CliError(f"{who} sign-in has expired - sign in again on AI Providers: {detail[-300:]}", login_bad=True)
    return CliError(f"{who} failed: {detail[-400:]}")


class ChatGPT(Spec):
    id, label, company = "chatgpt_plan", "ChatGPT", "OpenAI"
    npm, binary, login_kind, can_draw = "@openai/codex", "codex", "device", True
    plan_note = "Uses your ChatGPT plan (Plus, Pro, Business) through OpenAI's Codex helper."

    def env(self, home: Path) -> dict[str, str]:
        return base_env({"CODEX_HOME": str(home), "NO_COLOR": "1"})

    def _auth(self, home: Path) -> dict[str, Any]:
        try:
            return json.loads((home / "auth.json").read_text())
        except (OSError, ValueError):
            return {}

    def signed_in(self, home: Path) -> bool:
        a = self._auth(home)
        return bool((a.get("tokens") or {}).get("refresh_token") or (a.get("tokens") or {}).get("access_token"))

    def who(self, home: Path) -> dict[str, Any]:
        c = jwt_claims(str((self._auth(home).get("tokens") or {}).get("id_token") or ""))
        auth = c.get("https://api.openai.com/auth") or {}
        return {"email": c.get("email") or "", "plan": auth.get("chatgpt_plan_type") or ""}

    def start_login(self, login: Login) -> None:
        exe = self.bin()
        if not exe:
            raise CliError("The ChatGPT helper isn't installed yet")
        login.home.mkdir(parents=True, exist_ok=True)
        proc = subprocess.Popen([exe, "login", "--device-auth"], env=self.env(login.home), stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
                                start_new_session=(os.name == "posix"))
        login.proc, login.status = proc, "waiting"

        def watch():
            seen = ""
            for line in proc.stdout:                    # ends when the helper exits
                seen += clean(line)
                if not login.url:
                    m = re.search(r"https://auth\.openai\.com/\S+", seen)
                    login.url = m.group(0) if m else ""
                if not login.code:
                    m = re.search(r"\b([A-Z0-9]{4,5}-[A-Z0-9]{4,6})\b", seen)
                    login.code = m.group(1) if m else ""
            proc.wait()
            ok = proc.returncode == 0 and self.signed_in(login.home)
            login.finish(ok, "" if ok else (clean(seen).strip().splitlines() or ["The sign-in didn't finish"])[-1][:200])
        threading.Thread(target=watch, daemon=True, name="plan-login-chatgpt").start()

    def _exec(self, home: Path, model: Optional[str], prompt: str, timeout: int, work: Path) -> tuple[str, dict[str, Any]]:
        exe = self.bin()
        if not exe:
            raise CliError("The ChatGPT helper isn't installed - open AI Providers and press Install")
        work.mkdir(parents=True, exist_ok=True)
        out_file = work / f"answer-{os.getpid()}-{threading.get_ident()}-{int(time.time() * 1000)}.txt"
        cmd = [exe, "exec", "--skip-git-repo-check", "--ephemeral", "--sandbox", "read-only", "--color", "never",
               "--json", "-C", str(work), "-o", str(out_file)]
        if model and model != "default":
            cmd += ["-m", model]
        cmd.append(prompt)
        r = run(cmd, self.env(home), work, timeout)
        usage: dict[str, Any] = {}
        errors = []
        for line in (r.stdout or "").splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            kind = str(ev.get("type") or "")
            if kind == "turn.completed" and isinstance(ev.get("usage"), dict):
                usage = ev["usage"]
            if kind in ("error", "turn.failed"):
                errors.append(str(ev.get("message") or (ev.get("error") or {}).get("message") or ev))
        try:
            text = out_file.read_text().strip()
        except OSError:
            text = ""
        finally:
            out_file.unlink(missing_ok=True)
        if r.returncode != 0 or (errors and not text):
            raise _classify(" ".join(errors) or clean(r.stderr or r.stdout or "no output"), "ChatGPT")
        return text, usage

    def ask(self, home, model, prompt, timeout, work):
        prompt = ("Answer the request below directly in your reply. Don't run commands or touch files.\n\n" + prompt)
        text, usage = self._exec(home, model, prompt, timeout, work)
        if not text:
            raise CliError("ChatGPT returned an empty answer")
        return text, usage.get("input_tokens"), usage.get("output_tokens")

    def draw(self, home, model, prompt, timeout, work):
        gen = home / "generated_images"
        before = time.time() - 1
        ask = ("Generate one image with your built-in image generation tool. Don't write code, don't run commands, "
               "and don't ask questions. Picture to make:\n\n" + prompt)
        text, _ = self._exec(home, model, ask, timeout, work)
        new = [p for p in gen.rglob("*") if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif")
               and p.stat().st_mtime >= before] if gen.exists() else []
        if not new:
            raise CliError("ChatGPT didn't make a picture" + (f": {text[:200]}" if text else ""))
        pic = max(new, key=lambda p: p.stat().st_mtime)
        mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}.get(pic.suffix.lower(), "image/png")
        data = pic.read_bytes()
        try:
            pic.unlink()
        except OSError:
            pass
        return data, mime


class Gemini(Spec):
    id, label, company = "gemini_plan", "Gemini", "Google"
    npm, binary, login_kind, can_draw = "@google/gemini-cli", "gemini", "paste", False
    plan_note = "Uses your Google account (Google AI Pro gives higher limits) through Google's Gemini CLI helper."

    def env(self, home: Path) -> dict[str, str]:
        return base_env({"GEMINI_CLI_HOME": str(home), "GOOGLE_GENAI_USE_GCA": "true", "NO_BROWSER": "true",
                         "GEMINI_CLI_TRUST_WORKSPACE": "true", "NO_COLOR": "1"})

    def _dir(self, home: Path) -> Path:
        return home / ".gemini"

    def signed_in(self, home: Path) -> bool:
        return (self._dir(home) / "oauth_creds.json").exists()

    def who(self, home: Path) -> dict[str, Any]:
        try:
            return {"email": json.loads((self._dir(home) / "google_accounts.json").read_text()).get("active") or "", "plan": ""}
        except (OSError, ValueError):
            return {}

    def _settings(self, home: Path) -> None:
        d = self._dir(home)
        d.mkdir(parents=True, exist_ok=True)
        f = d / "settings.json"
        try:
            s = json.loads(f.read_text())
        except (OSError, ValueError):
            s = {}
        s.setdefault("security", {}).setdefault("auth", {})["selectedType"] = "oauth-personal"
        f.write_text(json.dumps(s, indent=2))

    def start_login(self, login: Login) -> None:
        exe = self.bin()
        if not exe:
            raise CliError("The Gemini helper isn't installed yet")
        if os.name != "posix":
            raise CliError("Google sign-in from inside the Den works on Mac for now. On Windows, open a terminal, "
                           "run 'gemini' once and pick 'Sign in with Google'.")
        import fcntl
        import pty
        import struct
        import termios
        self._settings(login.home)
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 60, 2000, 0, 0))   # wide, so the link stays on one line
        work = login.home / "work"
        work.mkdir(parents=True, exist_ok=True)
        env = {**self.env(login.home), "TERM": "xterm-256color", "COLUMNS": "2000", "LINES": "60"}
        proc = subprocess.Popen([exe, "--skip-trust"], stdin=slave, stdout=slave, stderr=slave, env=env, cwd=str(work),
                                start_new_session=True)
        os.close(slave)
        login.proc, login.master, login.status = proc, master, "waiting"

        def watch():
            buf, sent = "", False
            deadline = time.time() + 15 * 60
            try:
                while time.time() < deadline and login.status not in ("done", "failed"):
                    r, _, _ = select.select([master], [], [], 0.5)
                    if r:
                        try:
                            chunk = os.read(master, 65536)
                        except OSError:
                            chunk = b""
                        if not chunk and proc.poll() is not None:
                            break
                        buf = (buf + clean(chunk.decode("utf-8", "replace")))[-200000:]
                    if not login.url:
                        m = re.search(r"https://accounts\.google\.com/o/oauth2/\S+", buf.replace("\n", ""))
                        if m and "Enter the authorization code" in buf:
                            login.url = m.group(0).split("Enter")[0]
                            login.status = "need_code"
                    if login._code_in and not sent:
                        os.write(master, login._code_in.encode() + b"\r")
                        sent, login.status = True, "checking"
                        buf = ""
                    if sent and self.signed_in(login.home):
                        time.sleep(1)
                        return login.finish(True)
                    if sent and re.search(r"(failed|invalid_grant|error)", buf, re.I) and "authoriz" in buf.lower():
                        return login.finish(False, "Google didn't accept that code. Start again and paste the new code.")
                    if proc.poll() is not None and not r:
                        break
                login.finish(self.signed_in(login.home), "The sign-in timed out" if time.time() >= deadline else "The Gemini helper stopped")
            finally:
                kill_tree(proc)
                try:
                    os.close(master)
                except OSError:
                    pass
        threading.Thread(target=watch, daemon=True, name="plan-login-gemini").start()

    def ask(self, home, model, prompt, timeout, work):
        exe = self.bin()
        if not exe:
            raise CliError("The Gemini helper isn't installed - open AI Providers and press Install")
        self._settings(home)
        cmd = [exe, "--skip-trust", "--approval-mode", "plan", "--output-format", "json"]
        if model and model != "default":
            cmd += ["-m", model]
        cmd += ["-p", prompt]
        r = run(cmd, self.env(home), work, timeout)
        start = (r.stdout or "").find("{")
        try:
            data = json.loads(r.stdout[start:]) if start >= 0 else {}
        except ValueError:
            data = {}
        err = data.get("error") or {}
        text = str(data.get("response") or "").strip()
        if r.returncode != 0 or err or not text:
            detail = str(err.get("message") or "") or clean(r.stderr or r.stdout or "no answer")
            if not detail.strip() and not text:
                detail = "Gemini returned an empty answer"
            raise _classify(detail, "Gemini")
        tin = tout = 0
        for m in ((data.get("stats") or {}).get("models") or {}).values():
            t = (m or {}).get("tokens") or {}
            tin += int(t.get("prompt") or t.get("input") or 0)
            tout += int(t.get("candidates") or t.get("output") or 0)
        return text, tin or None, tout or None


SPECS: dict[str, Spec] = {s.id: s for s in (ChatGPT(), Gemini())}
