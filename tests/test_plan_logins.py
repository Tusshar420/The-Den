"""modules/plan_logins: signing in with ChatGPT / Google plans. The helper programs (Codex, Gemini CLI)
are faked; checks the Den's hooks go in and come out cleanly, accounts rotate on a plan limit,
models are added once, and errors read plainly."""

import importlib.util
import logging
import sys
import tempfile
import types
from pathlib import Path
from unittest import mock

from tests.helpers import ROOT, TestBase

PKG_DIR = ROOT / "modules" / "plan_logins"
pkg = types.ModuleType("plan_logins_test_pkg")
pkg.__path__ = [str(PKG_DIR)]
sys.modules["plan_logins_test_pkg"] = pkg
for name in ("clis", "module"):
    spec = importlib.util.spec_from_file_location(f"plan_logins_test_pkg.{name}", PKG_DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
clis = sys.modules["plan_logins_test_pkg.clis"]
pl = sys.modules["plan_logins_test_pkg.module"]

import db  # noqa: E402
import providers  # noqa: E402
import router  # noqa: E402
from octopus import api as oapi  # noqa: E402
from octopus import models as model_admin  # noqa: E402


class FakeCtx:
    def __init__(self):
        self.config, self.state, self.commands, self.cleanups = {}, {}, {}, []
        self.log = logging.getLogger("test.plan_logins")

    def get_state(self, k, default=None):
        return self.state.get(k, default)

    def set_state(self, k, v):
        self.state[k] = v

    def register_command(self, name, fn, desc):
        self.commands[name] = fn

    def add_cleanup(self, fn):
        self.cleanups.append(fn)

    def close(self):
        for fn in reversed(self.cleanups):
            fn()


class FakeSpec(clis.Spec):
    id, label, company, binary, can_draw = "chatgpt_plan", "ChatGPT", "OpenAI", "fake", True

    def __init__(self):
        self.answers = {}     # account folder name -> answer text, or a CliError to raise
        self.calls = []

    def bin(self):
        return "/bin/true"

    def signed_in(self, home):
        return (home / "ok").exists()

    def ask(self, home, model, prompt, timeout, work):
        self.calls.append(home.name)
        a = self.answers.get(home.name, "OK")
        if isinstance(a, Exception):
            raise a
        return a, 5, 1

    def draw(self, home, model, prompt, timeout, work):
        return b"\x89PNG fake", "image/png"


class PlanLogins(TestBase):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.spec = FakeSpec()
        for p in (mock.patch.object(pl, "HOMES", Path(self.tmp.name)),
                  mock.patch.dict(clis.SPECS, {"chatgpt_plan": self.spec}, clear=True)):
            p.start()
            self.addCleanup(p.stop)
        self.orig_ready, self.orig_image = providers.provider_ready, providers.generate_image
        self.ctx = FakeCtx()
        self.mod = pl.Module()
        self.mod.initialize(self.ctx)
        self.addCleanup(self.ctx.close)

    def add_account(self, aid, signed_in=True):
        home = Path(self.tmp.name) / "chatgpt_plan" / aid
        home.mkdir(parents=True, exist_ok=True)
        if signed_in:
            (home / "ok").write_text("1")
        items = self.mod._accounts("chatgpt_plan") + [{"id": aid, "label": aid, "email": aid + "@x.com"}]
        self.mod._save_accounts("chatgpt_plan", items)

    def test_hooks_go_in_and_come_out(self):
        self.assertIn("chatgpt_plan", providers.COMPLETERS)
        self.assertIn("chatgpt_plan", oapi.PROVIDER_LABELS)
        self.assertIn("chatgpt_plan", model_admin.PROVIDERS)
        self.assertIsNot(providers.provider_ready, self.orig_ready)
        self.assertEqual(providers.provider_ready("openai"), self.orig_ready("openai"))   # others untouched
        self.ctx.close()
        self.ctx.cleanups = []
        self.assertIs(providers.provider_ready, self.orig_ready)
        self.assertIs(providers.generate_image, self.orig_image)
        self.assertNotIn("chatgpt_plan", providers.COMPLETERS)
        self.assertNotIn("chatgpt_plan", model_admin.PROVIDERS)

    def test_not_ready_until_signed_in(self):
        ok, why = providers.provider_ready("chatgpt_plan")
        self.assertFalse(ok)
        self.assertIn("No ChatGPT account", why)
        self.add_account("a1")
        self.assertEqual(providers.provider_ready("chatgpt_plan"), (True, ""))

    def test_answer_runs_on_the_plan(self):
        self.add_account("a1")
        out = providers.COMPLETERS["chatgpt_plan"]("default", [{"role": "user", "content": "hi"}])
        self.assertEqual(out.text, "OK")
        self.assertTrue(self.mod._accounts("chatgpt_plan")[0].get("last_used"))

    def test_limit_moves_to_next_account_then_waits(self):
        self.add_account("a1")
        self.add_account("a2")
        self.spec.answers["a1"] = clis.CliError("limit", limited=True, retry_after=3600)
        out = providers.COMPLETERS["chatgpt_plan"]("default", [{"role": "user", "content": "hi"}])
        self.assertEqual(out.text, "OK")
        self.assertEqual(self.spec.calls, ["a1", "a2"])
        a1 = self.mod._accounts("chatgpt_plan")[0]
        self.assertTrue(a1["limited_until"])
        self.spec.answers["a2"] = clis.CliError("limit", limited=True, retry_after=600)
        with self.assertRaises(providers.ProviderError) as e:
            providers.COMPLETERS["chatgpt_plan"]("default", [{"role": "user", "content": "hi"}])
        self.assertTrue(e.exception.rate_limited)            # the task waits instead of failing
        self.assertFalse(providers.provider_ready("chatgpt_plan")[0])

    def test_picture_is_saved(self):
        self.add_account("a1")
        with mock.patch.object(providers, "IMAGES_DIR", Path(self.tmp.name) / "images"):
            out = providers.generate_image({"id": "chatgpt-plan-image", "provider": "chatgpt_plan", "model": "default",
                                            "label": "ChatGPT Images"}, "a red apple")
        self.assertIn("/octopus/images/", out.text)
        self.assertEqual(len(list((Path(self.tmp.name) / "images").iterdir())), 1)

    def test_models_added_once_and_routable(self):
        db.set_setting("custom_models", [])
        self.mod._ensure_models("chatgpt_plan")
        self.mod._ensure_models("chatgpt_plan")
        ids = [m["id"] for m in db.get_setting("custom_models")]
        self.assertEqual(sorted(ids), ["chatgpt-plan", "chatgpt-plan-image"])
        self.assertIn("chatgpt-plan-image", router.registry()["routing"]["categories"]["image"]["candidates"])
        self.assertEqual(router.lane_for(router.get_model("chatgpt-plan")), "api")

    def test_remove_signs_out(self):
        self.add_account("a1")
        r = self.ctx.commands["plan-remove"]('{"provider":"chatgpt_plan","id":"a1"}')
        self.assertEqual(r["providers"][0]["accounts"], [])
        self.assertFalse((Path(self.tmp.name) / "chatgpt_plan" / "a1").exists())

    def test_plain_errors(self):
        e = clis._classify("You've hit your usage limit. Try again in 2 hours 30 minutes.", "ChatGPT")
        self.assertTrue(e.limited)
        self.assertEqual(e.retry_after, 9000)
        self.assertTrue(clis._classify("Not logged in. Run codex login", "ChatGPT").login_bad)
        self.assertEqual(clis.retry_seconds("no time here"), 1800)
        self.assertIn("Instructions:", clis.prompt_text([{"role": "user", "content": "hi"}], "be kind"))
