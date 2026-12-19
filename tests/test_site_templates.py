import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

SPEC = importlib.util.spec_from_file_location("site_templates_mod", Path(__file__).resolve().parent.parent / "modules/site_templates/module.py")
st = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(st)


class FakeCtx:
    def __init__(self, root):
        self.config = {"sites_root": str(root), "category": "work"}
        self.state = {}
        self.cmds = {}
        self.log = mock.Mock()

    def add_cleanup(self, fn):
        pass

    def register_command(self, name, fn, desc):
        self.cmds[name] = fn

    def get_state(self, k, d=None):
        return self.state.get(k, d)

    def set_state(self, k, v):
        self.state[k] = v


class FakeDb:
    def __init__(self):
        self.projects, self.tasks = [], []

    def get_project_by_name(self, n):
        return next((p for p in self.projects if p["name"] == n), None)

    def project_categories(self):
        return ("work", "personal")

    def add_project(self, name, path, cat):
        p = {"id": len(self.projects) + 1, "name": name, "path": path, "category": cat}
        self.projects.append(p)
        return p

    def add_task(self, pid, prompt, title=None, source=None):
        t = {"id": len(self.tasks) + 1, "project_id": pid, "prompt": prompt, "title": title, "source": source, "status": "queued"}
        self.tasks.append(t)
        return t

    def get_task(self, i):
        return self.tasks[i - 1]


class SiteTemplatesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ctx = FakeCtx(self.tmp.name)
        self.db = FakeDb()
        p = mock.patch.dict("sys.modules", {"db": self.db})
        p.start()
        self.addCleanup(p.stop)
        self.m = st.Module()
        self.m.initialize(self.ctx)

    def call(self, cmd, **kw):
        return self.ctx.cmds[cmd](json.dumps(kw))

    def test_list_has_frostline_with_preview(self):
        r = self.call("sitetemplates-list")
        t = {x["id"]: x for x in r["templates"]}
        self.assertTrue(t["frostline"]["preview"].startswith("data:image/jpeg"))

    def test_reuse_copies_and_makes_project(self):
        r = self.call("sitetemplates-reuse", template="frostline", name="Northern Lights")
        self.assertTrue(r["ok"], r)
        dest = Path(r["site"]["folder"])
        self.assertTrue((dest / "index.html").is_file())
        self.assertFalse((dest / "node_modules").exists())
        self.assertEqual(self.db.projects[0]["path"], str(dest))

    def test_traversal_name_is_safe_and_duplicates_get_suffix(self):
        a = self.call("sitetemplates-reuse", template="frostline", name="../../x")
        self.assertEqual(Path(a["site"]["folder"]).parent, Path(self.tmp.name).resolve())
        b = self.call("sitetemplates-reuse", template="frostline", name="../../x")
        self.assertNotEqual(a["site"]["folder"], b["site"]["folder"])
        self.assertNotEqual(self.db.projects[0]["name"], self.db.projects[1]["name"])

    def test_generate_queues_task_with_skill_and_details(self):
        r = self.call("sitetemplates-generate", template="frostline", name="Cabin", business="Ski lodge", words="3 rooms")
        self.assertTrue(r["ok"], r)
        t = self.db.tasks[0]
        self.assertIn("website-animations", t["prompt"])
        self.assertIn("Ski lodge", t["prompt"])
        self.assertEqual(t["source"], "site_templates")

    def test_my_sites_listed_and_generate_without_skill(self):
        t = {x["id"]: x for x in self.call("sitetemplates-list")["templates"]}
        self.assertTrue(t["tideline-hotel"]["mine"] and t["velora-gt-car"]["mine"])
        r = self.call("sitetemplates-generate", template="velora-gt-car", name="Fast Cars")
        self.assertTrue(r["ok"], r)
        self.assertNotIn("Use the  skill", self.db.tasks[0]["prompt"])

    def test_pin_moves_to_top_and_unpins(self):
        r = self.call("sitetemplates-pin", template="frostline", pinned=True)
        self.assertTrue(r["pinned"])
        t = self.call("sitetemplates-list")["templates"]
        self.assertTrue(t[0]["pinned"] and t[0]["id"] == "frostline")  # pinned sorts first
        self.assertFalse(self.call("sitetemplates-pin", template="frostline", pinned=False)["pinned"])
        self.assertIn("error", self.call("sitetemplates-pin", template="nope"))

    def test_preview_serves_local_page(self):
        import urllib.request
        r = self.call("sitetemplates-preview", template="frostline")
        self.addCleanup(self.m._stop_servers)
        self.assertTrue(r["url"].startswith("http://127.0.0.1:"))
        self.assertIn(b"<html", urllib.request.urlopen(r["url"], timeout=5).read().lower())
        self.assertIn("error", self.call("sitetemplates-preview", template="../x"))

    def test_bad_input_is_refused(self):
        self.assertIn("error", self.call("sitetemplates-reuse", template="nope", name="A"))
        self.assertIn("error", self.call("sitetemplates-reuse", template="frostline", name="!!!"))
        self.assertEqual(self.db.projects, [])


if __name__ == "__main__":
    unittest.main()
