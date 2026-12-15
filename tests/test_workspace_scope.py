"""Den 2.2 strict workspaces (den_scope.py): a request names its workspace, and nothing from another workspace
comes back - lists, search, counts, usage, single items by address - while General's chats keep the workspace
they were started in."""

from unittest import mock

from fastapi.testclient import TestClient

from tests.helpers import TestBase  # noqa: I001 - first, so the shell's real API keys are cleared before api/worker load

import api
import db
import den_scope


class Scope(TestBase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(api, "API_KEY", "k")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.c = TestClient(api.app, headers={"X-API-Key": "k"})
        self.work = db.add_project("Cmentor app", "", "work")
        self.home = db.add_project("Home stuff", "", "personal")
        self.general = db.get_project_by_name(db.GENERAL_PROJECT_NAME) or db.add_project(db.GENERAL_PROJECT_NAME, "", "personal")
        self.tw = db.add_task(self.work["id"], "fix the cmentor invoice bug", lane="api")
        self.th = db.add_task(self.home["id"], "plan the invoice for my holiday", lane="api")

    def get(self, path, area):
        return self.c.get(path, headers={"X-Den-Area": area})

    def test_lists_and_search_stay_in_their_workspace(self):
        ids = {t["id"] for t in self.get("/tasks", "work").json()}
        self.assertIn(self.tw["id"], ids)
        self.assertNotIn(self.th["id"], ids)
        found = {c["id"] for c in self.get("/messages?q=invoice", "work").json()["chats"]}
        self.assertEqual(found, {self.tw["id"]})
        found = {c["id"] for c in self.get("/messages?q=invoice", "personal").json()["chats"]}
        self.assertEqual(found, {self.th["id"]})
        names = {p["name"] for p in self.get("/projects", "work").json()}
        self.assertIn("Cmentor app", names)
        self.assertNotIn("Home stuff", names)

    def test_another_workspaces_item_is_not_found(self):
        self.assertEqual(self.get(f"/tasks/{self.th['id']}/thread", "work").status_code, 404)
        self.assertEqual(self.get(f"/projects/{self.home['id']}", "work").status_code, 404)
        self.assertEqual(self.get(f"/tasks/{self.tw['id']}/thread", "work").status_code, 200)

    def test_general_chats_belong_to_the_workspace_they_were_started_in(self):
        t = den_scope.use("work")
        try:
            chat = db.add_task(self.general["id"], "a cmentor question", lane="api")
        finally:
            den_scope.reset(t)
        reply = db.add_task(self.general["id"], "and a follow-up", thread_id=chat["id"], lane="api")   # e.g. the worker
        self.assertEqual(db.get_task(reply["id"])["area"], "work")
        self.assertIn(chat["id"], {x["id"] for x in self.get("/tasks", "work").json()})
        self.assertNotIn(chat["id"], {x["id"] for x in self.get("/tasks", "personal").json()})

    def test_counts_and_usage_are_per_workspace(self):
        db.log_usage("polish", "m", 10, 10, 1.5, task_id=self.th["id"])
        db.log_usage("polish", "m", 10, 10, 2.5, task_id=self.tw["id"])
        work = self.get("/usage/tokens", "work").json()["totals"]
        home = self.get("/usage/tokens", "personal").json()["totals"]
        self.assertAlmostEqual(work["spend_usd"], 2.5)
        self.assertAlmostEqual(home["spend_usd"], 1.5)
        self.assertEqual(self.get("/queue/status", "work").json()["counts"].get("queued"), 1)

    def test_without_a_workspace_nothing_is_cut(self):
        ids = {t["id"] for t in self.c.get("/tasks").json()}
        self.assertTrue({self.tw["id"], self.th["id"]} <= ids)

    def test_all_workspaces_shows_everything(self):
        ids = {t["id"] for t in self.get("/tasks", "all").json()}
        self.assertTrue({self.tw["id"], self.th["id"]} <= ids)
        self.assertEqual(self.get(f"/tasks/{self.th['id']}/thread", "all").status_code, 200)
