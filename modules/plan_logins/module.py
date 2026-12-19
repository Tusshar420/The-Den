"""
Sign in with your AI plans (ChatGPT, Google Gemini) so the Den runs on them instead of paid API keys.

Claude already works this way (Claude Code on your Claude accounts, accounts.py). This module adds
the same for other companies through their own free helper programs (clis.py):
  - ChatGPT: OpenAI's Codex helper, "Sign in with ChatGPT" (a link + a one-time code). Answers and pictures.
  - Gemini:  Google's Gemini CLI, "Sign in with Google" (a link; you paste back Google's code). Answers.

Each signed-in account has its own folder under plan_logins/ (never in git or in an installer).
Several accounts per company are tried in order; one that hits its plan limit rests until it resets.

How it plugs in, without touching or restarting the core:
  - adds a provider per company to providers.COMPLETERS, and answers providers.provider_ready /
    providers.generate_image for them (the originals are kept and put back on stop);
  - adds a model per company to the AI Providers list (custom_models), cheapest-first so routing prefers it.

Commands (JSON string in, dict out): plan-status, plan-install, plan-login-start, plan-login-code,
plan-login-cancel, plan-remove, plan-test, plan-move.
"""

from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from . import clis

ROOT = Path(__file__).resolve().parents[2]
HOMES = ROOT / "plan_logins"

# The models each company adds to AI Providers. Same shape as octopus/models.py _clean().
TEXT_BASE = {"modality": "text", "enabled": True, "coding": 4, "reasoning": 5, "cost": 1, "speed": 3,
             "vision": False, "web_search": False, "capabilities": ["writing", "reasoning", "general"],
             "price_per_mtok": None}
MODELS = {
    "chatgpt_plan": [
        {**TEXT_BASE, "id": "chatgpt-plan", "label": "ChatGPT (your plan)", "model": "default", "context_tokens": 200000,
         "_note": "Runs on your signed-in ChatGPT plan - no API cost."},
        {"id": "chatgpt-plan-image", "label": "ChatGPT Images (your plan)", "model": "default", "modality": "image",
         "enabled": True, "coding": 0, "reasoning": 0, "cost": 1, "speed": 2, "vision": False, "web_search": False,
         "context_tokens": 0, "capabilities": ["image_generation"], "price_per_image": 0.0, "use_for": ["image"],
         "_note": "Pictures from your signed-in ChatGPT plan - no API cost."},
    ],
    "gemini_plan": [
        {**TEXT_BASE, "id": "gemini-plan", "label": "Gemini (your Google plan)", "model": "default", "context_tokens": 1000000,
         "_note": "Runs on your signed-in Google account - no API cost."},
    ],
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Module:
    def initialize(self, ctx):
        self.ctx = ctx
        self.lock = threading.Lock()
        self.logins: dict[str, clis.Login] = {}
        self.installing: dict[str, str] = {}
        HOMES.mkdir(mode=0o700, exist_ok=True)
        try:
            os.chmod(HOMES, 0o700)
        except OSError:
            pass
        self._hook_core()
        self._hook_side_jobs()
        self._refresh_labels()
        for name, fn, desc in [
            ("plan-status", self.status, "Signed-in plan accounts and helpers"),
            ("plan-install", self.install, "Install a company's sign-in helper"),
            ("plan-login-start", self.login_start, "Start signing in an account"),
            ("plan-login-code", self.login_code, "Paste the code the company showed"),
            ("plan-login-cancel", self.login_cancel, "Stop a sign-in"),
            ("plan-remove", self.remove, "Sign an account out of the Den"),
            ("plan-test", self.test, "Ask a signed-in account a tiny question"),
            ("plan-move", self.move, "Make an account the first one tried"),
            ("plan-alias", self.alias, "Give an account a custom display name"),
        ]:
            ctx.register_command(name, self._command(fn), desc)

    def stop(self):
        for lg in list(self.logins.values()):
            lg.cancel()

    # ------------------------------------------------------------ core hooks

    def _hook_core(self) -> None:
        import providers
        from octopus import api as oapi
        from octopus import models as model_admin

        orig_ready, orig_image = providers.provider_ready, providers.generate_image
        mine = clis.SPECS

        def provider_ready(provider: str):
            if provider in mine:
                return self._ready(provider)
            return orig_ready(provider)

        def generate_image(model_cfg, prompt, timeout=180):
            if model_cfg.get("provider") in mine:
                return self._draw(model_cfg, prompt, timeout)
            return orig_image(model_cfg, prompt, timeout)

        providers.provider_ready, providers.generate_image = provider_ready, generate_image
        for pid, spec in mine.items():
            providers.COMPLETERS[pid] = self._completer(pid)
            oapi.PROVIDER_LABELS[pid] = (f"{spec.label} (your plan)", spec.plan_note)
            model_admin.PROVIDERS[pid] = f"{spec.label} (your plan)"

        def undo():
            if providers.provider_ready is provider_ready:
                providers.provider_ready = orig_ready
            if providers.generate_image is generate_image:
                providers.generate_image = orig_image
            for pid in mine:
                providers.COMPLETERS.pop(pid, None)
                oapi.PROVIDER_LABELS.pop(pid, None)
                model_admin.PROVIDERS.pop(pid, None)
        self.ctx.add_cleanup(undo)

    def _hook_side_jobs(self) -> None:
        """Small jobs (polishing, task names, summaries) go to a signed-in plan instead of a paid API
        model. If that plan can't answer right now (signed out, resting after its limit), the usual
        cheapest model is used, so nothing stops working."""
        import router
        want = str(self.ctx.config.get("side_jobs_model", "chatgpt-plan") or "").strip()
        if not want:
            return
        orig = router.cheapest_api_model

        def cheapest_api_model():
            m = next((m for m in router.registry().get("models", []) if m.get("id") == want), None)
            if m and router.lane_for(m) == "api" and router.availability(m)[0]:
                return m
            return orig()

        router.cheapest_api_model = cheapest_api_model

        def undo():
            if router.cheapest_api_model is cheapest_api_model:
                router.cheapest_api_model = orig
        self.ctx.add_cleanup(undo)

    def _ready(self, pid: str) -> tuple[bool, str]:
        spec = clis.SPECS[pid]
        if not spec.bin():
            return False, f"The {spec.label} helper isn't installed - open AI Providers to install it"
        if not self._usable(pid):
            accts = self._accounts(pid)
            if not accts:
                return False, f"No {spec.label} account signed in yet"
            return False, f"Every {spec.label} account is resting after its plan limit"
        return True, ""

    def _completer(self, pid: str) -> Callable:
        def complete(model, messages, instructions=None, timeout=120):
            import providers
            if any(m.get("images") for m in messages):
                raise providers.ProviderError(f"{clis.SPECS[pid].label} (your plan) can't read pictures here yet")
            prompt = clis.prompt_text(messages, instructions)
            text, tin, tout = self._each_account(pid, lambda spec, home: spec.ask(home, model, prompt, max(timeout, 90), self._work(pid)))
            return providers.Completion(text, tin, tout)
        return complete

    def _draw(self, model_cfg: dict[str, Any], prompt: str, timeout: int):
        import providers
        pid = model_cfg["provider"]
        data, mime = self._each_account(pid, lambda spec, home: spec.draw(home, model_cfg.get("model"), prompt, max(timeout, 240), self._work(pid)))
        name = providers._save_image(base64.b64encode(data).decode(), mime, prompt)
        alt = " ".join(prompt.split()).replace("]", "")[:80]
        return providers.Completion(f"![{alt}](/octopus/images/{name})\n\nMade with {model_cfg.get('label', 'your plan')}.")

    def _each_account(self, pid: str, call: Callable[[clis.Spec, Path], Any]) -> Any:
        """call(spec, home) on the first usable account; on a plan limit, rest that account and try the next."""
        import providers
        spec = clis.SPECS[pid]
        usable = self._usable(pid)
        if not usable:
            ok, why = self._ready(pid)
            rest = [a.get("limited_until") for a in self._accounts(pid) if a.get("limited_until")]
            wait = None
            if rest:
                wait = max(60, int(min(datetime.fromisoformat(t).timestamp() for t in rest) - time.time()))
            raise providers.ProviderError(why, rate_limited=bool(rest), retry_after=wait)
        last: Optional[clis.CliError] = None
        for a in usable:
            try:
                out = call(spec, self._home(pid, a["id"]))
                self._patch(pid, a["id"], last_used=_now(), error=None, limited_until=None)
                self._refresh_labels(pid)
                return out
            except clis.CliError as e:
                last = e
                if e.limited:
                    until = datetime.fromtimestamp(time.time() + (e.retry_after or 1800), timezone.utc).isoformat(timespec="seconds")
                    self._patch(pid, a["id"], limited_until=until, error=str(e)[:300])
                    self._refresh_labels(pid)
                    continue
                if e.login_bad:
                    self._patch(pid, a["id"], error=str(e)[:300])
                    self._refresh_labels(pid)
                    continue
                raise providers.ProviderError(str(e))
            except OSError as e:
                raise providers.ProviderError(f"Couldn't start the {spec.label} helper: {e}")
        raise providers.ProviderError(str(last), rate_limited=bool(last and last.limited),
                                      retry_after=last.retry_after if last else None)

    # ------------------------------------------------------------ accounts

    def _accounts(self, pid: str) -> list[dict[str, Any]]:
        return list((self.ctx.get_state("accounts") or {}).get(pid) or [])

    def _save_accounts(self, pid: str, items: list[dict[str, Any]]) -> None:
        allx = dict(self.ctx.get_state("accounts") or {})
        allx[pid] = items
        self.ctx.set_state("accounts", allx)

    def _patch(self, pid: str, aid: str, **changes: Any) -> None:
        with self.lock:
            items = self._accounts(pid)
            for a in items:
                if a["id"] == aid:
                    a.update(changes)
            self._save_accounts(pid, items)

    def _usable(self, pid: str) -> list[dict[str, Any]]:
        spec, now = clis.SPECS[pid], time.time()
        out = []
        for a in self._accounts(pid):
            lim = a.get("limited_until")
            if lim and datetime.fromisoformat(lim).timestamp() > now:
                continue
            if spec.signed_in(self._home(pid, a["id"])):
                out.append(a)
        return out

    def _active(self, pid: str) -> Optional[dict[str, Any]]:
        """The account the Den will use next (first one that is signed in and not resting)."""
        usable = self._usable(pid)
        return usable[0] if usable else None

    def _refresh_labels(self, pid: Optional[str] = None) -> None:
        """Put the account in use into the model name, e.g. "ChatGPT (your plan · me@x.com)"."""
        try:
            import db
            stored = list(db.get_setting("custom_models", []) or [])
            changed = False
            for p in ([pid] if pid else list(clis.SPECS)):
                base = {m["id"]: m["label"] for m in MODELS.get(p, [])}
                act = self._active(p)
                who = (act.get("alias") or act.get("email") or act.get("label") or "") if act else ""
                for m in stored:
                    if m.get("id") in base:
                        want = base[m["id"]]
                        if who:
                            want = want[:-1] + " \u00b7 " + who + ")" if want.endswith(")") else f"{want} ({who})"
                        if m.get("label") != want:
                            m["label"] = want
                            changed = True
            if changed:
                db.set_setting("custom_models", stored)
        except Exception:
            self.ctx.log.exception("plan_logins: couldn't update model names")

    def _home(self, pid: str, aid: str) -> Path:
        return HOMES / pid / aid

    def _work(self, pid: str) -> Path:
        return HOMES / pid / "_work"

    def _ensure_models(self, pid: str) -> None:
        """Add this company's models to AI Providers (once), so routing can use them."""
        import db
        from octopus import models as model_admin
        stored = list(db.get_setting("custom_models", []) or [])
        have = {m.get("id") for m in stored}
        added = False
        for m in MODELS.get(pid, []):
            if m["id"] in have:
                continue
            entry = dict(m)
            if "use_for" not in entry:
                entry["use_for"] = model_admin.categories_for(pid, entry["modality"])
            entry["provider"] = pid
            stored.append(entry)
            added = True
        if added:
            db.set_setting("custom_models", stored)

    # ------------------------------------------------------------ commands

    def _command(self, fn: Callable[[dict], dict]):
        def run(arg: str):
            try:
                data = json.loads(arg) if arg and arg.strip() else {}
                if not isinstance(data, dict):
                    data = {}
            except ValueError:
                data = {}
            try:
                return fn(data)
            except clis.CliError as e:
                return {"error": str(e)}
            except Exception as e:
                self.ctx.log.exception("plan_logins command failed")
                return {"error": f"That didn't work: {e}"}
        return run

    def status(self, data: dict[str, Any]) -> dict[str, Any]:
        out = []
        now = time.time()
        for pid, spec in clis.SPECS.items():
            accts = []
            act = self._active(pid)
            for a in self._accounts(pid):
                home = self._home(pid, a["id"])
                lim = a.get("limited_until")
                resting = bool(lim and datetime.fromisoformat(lim).timestamp() > now)
                accts.append({"id": a["id"], "label": a.get("label") or "", "alias": a.get("alias") or "", "email": a.get("email") or "", "plan": a.get("plan") or "",
                              "added": a.get("added"), "last_used": a.get("last_used"), "signed_in": spec.signed_in(home),
                              "active": bool(act and act["id"] == a["id"]),
                              "resting_until": lim if resting else None, "error": a.get("error") if not resting else None})
            lg = next((l for l in self.logins.values() if l.spec.id == pid and l.status not in ("done", "failed")), None)
            out.append({"id": pid, "label": spec.label, "company": spec.company, "note": spec.plan_note,
                        "installed": bool(spec.bin()), "installing": self.installing.get(pid), "can_draw": spec.can_draw,
                        "login_kind": spec.login_kind, "accounts": accts, "login": lg.public() if lg else None,
                        "login_id": next((k for k, v in self.logins.items() if v is lg), None) if lg else None})
        return {"providers": out, "npm": bool(clis.find_bin("npm"))}

    def install(self, data: dict[str, Any]) -> dict[str, Any]:
        pid = data.get("provider")
        spec = clis.SPECS.get(pid)
        if not spec:
            return {"error": "Unknown provider"}
        if spec.bin():
            return self.status({})
        npm = clis.find_bin("npm")
        if not npm:
            return {"error": "Node.js isn't installed on this computer. Install it from nodejs.org, then press Install again."}
        if self.installing.get(pid) == "installing":
            return self.status({})
        self.installing[pid] = "installing"

        def go():
            try:
                r = subprocess.run([npm, "install", "-g", spec.npm], capture_output=True, text=True, timeout=900,
                                   env=clis.base_env({}), stdin=subprocess.DEVNULL)
                self.installing[pid] = "" if r.returncode == 0 and spec.bin() else "failed: " + clis.clean(r.stderr or r.stdout)[-200:]
            except Exception as e:
                self.installing[pid] = f"failed: {e}"
        threading.Thread(target=go, daemon=True, name=f"plan-install-{pid}").start()
        return self.status({})

    def login_start(self, data: dict[str, Any]) -> dict[str, Any]:
        pid = data.get("provider")
        spec = clis.SPECS.get(pid)
        if not spec:
            return {"error": "Unknown provider"}
        for k, lg in list(self.logins.items()):           # one sign-in per company at a time
            if lg.spec.id == pid:
                lg.cancel()
                self.logins.pop(k, None)
        aid = uuid.uuid4().hex[:10]
        home = self._home(pid, aid)
        home.mkdir(parents=True, exist_ok=True)
        lg = clis.Login(spec, home, str(data.get("label") or "").strip()[:60])
        lg.on_done = lambda l, pid=pid, aid=aid: self._login_done(pid, aid, l)
        spec.start_login(lg)
        lid = uuid.uuid4().hex[:12]
        self.logins[lid] = lg
        deadline = time.time() + 20                         # wait for the link so the page can show it at once
        while time.time() < deadline and not lg.url and lg.status not in ("done", "failed"):
            time.sleep(0.3)
        return {**self.status({}), "login_id": lid, "login": lg.public()}

    def _login_done(self, pid: str, aid: str, lg: clis.Login) -> None:
        if lg.status != "done":
            shutil.rmtree(lg.home, ignore_errors=True)
            return
        spec = clis.SPECS[pid]
        who = spec.who(lg.home)
        with self.lock:
            items = [a for a in self._accounts(pid) if a["id"] != aid]
            dup = next((a for a in items if who.get("email") and a.get("email") == who.get("email")), None)
            if dup:                                           # same person signed in again: refresh, don't double up
                shutil.rmtree(self._home(pid, dup["id"]), ignore_errors=True)
                shutil.move(str(lg.home), str(self._home(pid, dup["id"])))
                dup.update(error=None, limited_until=None, plan=who.get("plan") or dup.get("plan"))
            else:
                items.append({"id": aid, "label": lg.label or who.get("email") or f"{spec.label} account",
                              "email": who.get("email") or "", "plan": who.get("plan") or "", "added": _now()})
            self._save_accounts(pid, items)
        self._ensure_models(pid)
        self._refresh_labels(pid)
        self.ctx.log.info("%s account signed in (%s)", spec.label, who.get("email") or aid)

    def login_code(self, data: dict[str, Any]) -> dict[str, Any]:
        lg = self.logins.get(str(data.get("login_id") or ""))
        if not lg:
            return {"error": "That sign-in has ended. Start again."}
        code = str(data.get("code") or "").strip()
        if not code:
            return {"error": "Paste the code first"}
        lg.send_code(code)
        deadline = time.time() + 25
        while time.time() < deadline and lg.status not in ("done", "failed"):
            time.sleep(0.5)
        return {**self.status({}), "login": lg.public()}

    def login_cancel(self, data: dict[str, Any]) -> dict[str, Any]:
        lg = self.logins.pop(str(data.get("login_id") or ""), None)
        if lg:
            lg.cancel()
        return self.status({})

    def remove(self, data: dict[str, Any]) -> dict[str, Any]:
        pid, aid = data.get("provider"), str(data.get("id") or "")
        if pid not in clis.SPECS or not aid:
            return {"error": "Unknown account"}
        with self.lock:
            self._save_accounts(pid, [a for a in self._accounts(pid) if a["id"] != aid])
        shutil.rmtree(self._home(pid, aid), ignore_errors=True)
        self._refresh_labels(pid)
        return self.status({})

    def move(self, data: dict[str, Any]) -> dict[str, Any]:
        pid, aid = data.get("provider"), str(data.get("id") or "")
        with self.lock:
            items = self._accounts(pid)
            first = [a for a in items if a["id"] == aid]
            self._save_accounts(pid, first + [a for a in items if a["id"] != aid])
        self._refresh_labels(pid)
        return self.status({})

    def alias(self, data: dict[str, Any]) -> dict[str, Any]:
        pid, aid = data.get("provider"), str(data.get("id") or "")
        if pid not in clis.SPECS or not aid:
            return {"error": "Unknown account"}
        name = str(data.get("alias") or "").strip()[:24]
        with self.lock:
            items = self._accounts(pid)
            if not any(a["id"] == aid for a in items):
                return {"error": "Unknown account"}
            for a in items:
                if a["id"] == aid:
                    a["alias"] = name
            self._save_accounts(pid, items)
        self._refresh_labels(pid)
        return self.status({})

    def test(self, data: dict[str, Any]) -> dict[str, Any]:
        pid, aid = data.get("provider"), str(data.get("id") or "")
        spec = clis.SPECS.get(pid)
        a = next((x for x in self._accounts(pid) if x["id"] == aid), None) if spec else None
        if not a:
            return {"error": "Unknown account"}
        t0 = time.monotonic()
        try:
            text, _, _ = spec.ask(self._home(pid, aid), None, "Reply with the single word OK.", 120, self._work(pid))
        except clis.CliError as e:
            self._patch(pid, aid, error=str(e)[:300])
            return {**self.status({}), "test": {"ok": False, "error": str(e)[:300]}}
        self._patch(pid, aid, error=None, limited_until=None, last_used=_now())
        return {**self.status({}), "test": {"ok": True, "ms": int((time.monotonic() - t0) * 1000), "reply": text.strip()[:60]}}
