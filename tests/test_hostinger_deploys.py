"""modules/hostinger_deploys: the Deployments tab reads a project's Hostinger Node.js builds with the API token
saved in Env & credentials; the token only goes to Hostinger, never back to the page."""

import importlib.util
import io
import json
import logging
import urllib.error
from unittest import mock

from tests.helpers import ROOT, TestBase  # noqa: I001 - first, so the shell's real API keys are cleared before api/worker load

import db
import den_secrets as ds

_spec = importlib.util.spec_from_file_location("hostinger_deploys_module", ROOT / "modules/hostinger_deploys/module.py")
hd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hd)

TOKEN = "hst_secret_token_123"


class FakeCtx:
    def __init__(self):
        self.config, self.state, self.commands = {"cache_seconds": 60, "per_page": 25}, {}, {}
        self.log = logging.getLogger("test.hostinger_deploys")

    def register_command(self, name, fn, description=""):
        self.commands[name] = fn

    def get_state(self, key, default=None):
        return self.state.get(key, default)

    def set_state(self, key, value):
        self.state[key] = json.loads(json.dumps(value))


def build(uuid, state, when, sha="441e42e1aa", msg="Live site behind \"Coming soon\"", author="Tushar Goyal"):
    return {"uuid": uuid, "state": state, "created_at": when, "updated_at": when,
            "options": {"source_type": "git", "source_options": {"owner": "Tusshar420", "repository": "saatvikVaidya", "branch": "staging",
                                                                  "commit": {"hash": sha, "message": msg, "author": {"name": author, "avatar_url": None}}}}}


class FakeHostinger:
    """Stands in for urllib.request.urlopen: answers the two calls the module makes and records them."""
    def __init__(self, builds=None, status=200, sites=None):
        self.calls, self.status = [], status
        self.builds = builds if builds is not None else [build("b1", "completed", "2026-10-31T05:18:32Z", sha="c64e4cb8ff", msg="Delivery by hand"),
                                                         build("b2", "completed", "2026-10-31T05:47:46Z"),
                                                         build("b3", "failed", "2026-10-31T04:52:58Z", sha="3a086e01ee", msg="Admin lists")]
        self.sites = sites if sites is not None else [{"domain": "saatvikvaidya.com", "username": "u123456789"}, {"domain": "old.saatvikvaidya.com", "username": "u999"}]

    def __call__(self, req, timeout=None):
        self.calls.append(req)
        if self.status != 200:
            raise urllib.error.HTTPError(req.full_url, self.status, "err", {}, io.BytesIO(b'{"message":"Unauthenticated."}'))
        if "/websites?" in req.full_url:
            body = {"data": self.sites, "meta": {"total": len(self.sites)}}
        else:
            body = {"data": self.builds, "meta": {"current_page": 1, "per_page": 25, "total": len(self.builds)}}
        return io.BytesIO(json.dumps(body).encode())


class HostingerDeploys(TestBase):
    def setUp(self):
        super().setUp()
        ds._ready = False
        ds._key_cache.clear()
        self.ctx = FakeCtx()
        self.mod = hd.Module()
        self.mod.initialize(self.ctx)
        self.pid = db.add_project("SaatvikVaidya", self._tmp.name)["id"]

    def cred(self, label, password="", username="", platform="Hostinger", url=""):
        return ds.add_cred(self.pid, ds.CredIn(label=label, platform=platform, password=password, username=username, url=url))

    def setup_both(self):
        self.cred("HOSTINGER_API_TOKEN", TOKEN, url="https://hpanel.hostinger.com")
        self.cred("HOSTINGER_DOMAIN", "saatvikvaidya.com")

    def run_cmd(self, fake, **arg):
        with mock.patch.object(hd.urllib.request, "urlopen", fake):
            return self.ctx.commands["hostinger_deploys"](json.dumps({"id": self.pid, **arg}))

    def test_no_settings_asks_for_the_token_and_domain(self):
        r = self.run_cmd(FakeHostinger())
        self.assertEqual(r["state"], "setup")
        self.assertEqual(r["missing"], ["HOSTINGER_API_TOKEN", "HOSTINGER_DOMAIN"])
        self.cred("HOSTINGER_API_TOKEN", TOKEN)
        self.assertEqual(self.run_cmd(FakeHostinger())["missing"], ["HOSTINGER_DOMAIN"])

    def test_the_tab_shows_for_projects_with_anything_hostinger(self):
        self.assertEqual(self.ctx.commands["hostinger_projects"](""), {"projects": {}})
        self.cred("Admin login", "pw", platform="Custom", url="http://localhost:3000/")
        self.assertEqual(self.ctx.commands["hostinger_projects"](""), {"projects": {}})
        self.cred("Email", "pw", platform="Custom", url="https://hpanel.hostinger.com/v2/email")
        self.assertEqual(self.ctx.commands["hostinger_projects"](""), {"projects": {str(self.pid): {"ready": False}}})
        self.setup_both()
        self.assertEqual(self.ctx.commands["hostinger_projects"](""), {"projects": {str(self.pid): {"ready": True}}})

    def test_lists_builds_like_hpanel_with_the_newest_completed_as_current(self):
        self.setup_both()
        fake = FakeHostinger(builds=[build("b0", "running", "2026-10-31T06:00:00Z", sha="9999aaaa00", msg="Still building"),
                                     *FakeHostinger().builds])
        r = self.run_cmd(fake)
        self.assertEqual(r["state"], "ok")
        self.assertEqual([d["id"] for d in r["deploys"]], ["b0", "b2", "b1", "b3"])     # newest first
        self.assertEqual([d["current"] for d in r["deploys"]], [False, True, False, False])
        d = r["deploys"][1]
        self.assertEqual((d["author"], d["branch"], d["short"], d["state"]), ("Tushar Goyal", "staging", "441e42e1", "completed"))
        self.assertEqual(d["commit_url"], "https://github.com/Tusshar420/saatvikVaidya/commit/441e42e1aa")
        self.assertEqual((r["repo"], r["branch"], r["domain"], r["username"]), ("Tusshar420/saatvikVaidya", "staging", "saatvikvaidya.com", "u123456789"))
        # The account username is looked up by domain (exact match, not the substring one), then the builds.
        self.assertIn("/api/hosting/v1/websites?domain=saatvikvaidya.com", fake.calls[0].full_url)
        self.assertIn("/api/hosting/v1/accounts/u123456789/websites/saatvikvaidya.com/nodejs/builds?page=1&per_page=25", fake.calls[1].full_url)
        self.assertEqual(fake.calls[1].get_header("Authorization"), "Bearer " + TOKEN)
        self.assertNotIn(TOKEN, json.dumps(r))                       # the page never gets the token

    def test_short_cache_then_refresh_asks_again(self):
        self.setup_both()
        fake = FakeHostinger()
        self.assertFalse(self.run_cmd(fake)["cached"])
        self.assertTrue(self.run_cmd(fake)["cached"])
        self.assertEqual(len(fake.calls), 2)                           # websites + builds, once
        self.assertFalse(self.run_cmd(fake, refresh=True)["cached"])
        self.assertEqual(len(fake.calls), 3)                           # the username is remembered

    def test_friendly_labels_username_and_domain_cleanup(self):
        self.cred("Hostinger API token", TOKEN)
        self.cred("Hostinger domain", "", username="https://SaatvikVaidya.com/")
        self.cred("HOSTINGER_USERNAME", "u555")
        fake = FakeHostinger()
        r = self.run_cmd(fake)
        self.assertEqual((r["domain"], r["username"]), ("saatvikvaidya.com", "u555"))
        self.assertEqual(len(fake.calls), 1)                           # no lookup needed
        self.assertIn("/accounts/u555/websites/saatvikvaidya.com/", fake.calls[0].full_url)

    def test_a_rejected_token_is_a_friendly_error(self):
        self.setup_both()
        r = self.run_cmd(FakeHostinger(status=401))
        self.assertEqual(r["state"], "error")
        self.assertIn("didn't accept the API token", r["error"])
        self.assertNotIn(TOKEN, json.dumps(r))

    def test_unknown_domain_is_explained(self):
        self.setup_both()
        r = self.run_cmd(FakeHostinger(sites=[{"domain": "other.com", "username": "u1"}]))
        self.assertEqual(r["state"], "error")
        self.assertIn("no website called saatvikvaidya.com", r["error"])

    def test_bad_project(self):
        self.assertEqual(self.ctx.commands["hostinger_deploys"](json.dumps({"id": 99999})), {"error": "Project not found"})
