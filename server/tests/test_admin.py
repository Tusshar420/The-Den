import license as engine
from tests.helpers import ADMIN_KEY, ServerTest


class AdminTest(ServerTest):
    def setUp(self):
        super().setUp()
        self.priya = self.new_user("Priya Shah", "priya@example.com", ip="10.40.0.1")
        self.rahul = self.new_user("Rahul Mehta", "rahul@example.com", ip="10.40.0.2")
        db = self.app.state.db
        self.priya_id = db.user_by_email("priya@example.com")["id"]
        self.rahul_id = db.user_by_email("rahul@example.com")["id"]
        # Rahul joined later (make the order certain, whatever the clock did).
        db._conn.execute("UPDATE users SET joined_at = '2026-11-01T10:00:00Z' WHERE id = ?", (self.priya_id,))
        db._conn.execute("UPDATE users SET joined_at = '2026-11-02T10:31:00Z' WHERE id = ?", (self.rahul_id,))
        db._conn.commit()
        self.client.post("/den-license/v1/check", {"token": self.priya["token"], "machine": "a" * 32, "version": "2.1.0"})
        self.client.post("/v1/usage", {"token": self.priya["token"], "machine": "a" * 32, "counts": [
            {"feature": "projects", "uses": 42, "last_used": "2026-09-20T09:14:00Z"},
            {"feature": "crm", "uses": 7, "last_used": "2026-09-19T09:00:00Z"},
            {"feature": "notes", "uses": 7, "last_used": "2026-09-18T09:00:00Z"},
            {"feature": "app_open", "uses": 99, "last_used": "2026-09-21T08:00:00Z"},
            {"feature": "calendar", "uses": 2, "last_used": "2026-09-10T09:00:00Z"},
            {"feature": "course_studio", "uses": 1, "last_used": "2026-09-10T09:00:00Z"},
        ]})

    def test_key_required(self):
        for path in ("/v1/admin/users", f"/v1/admin/users/{self.priya_id}", f"/v1/admin/users/{self.priya_id}/features"):
            r = self.client.get(path, ip="10.41.0.1")
            self.assertEqual(r.status, 401)
            self.assertEqual(r.json(), {"error": "unauthorized", "message": "Admin key missing or wrong."})
            r = self.client.admin("GET", path, key="wrong", ip="10.41.0.2")
            self.assertEqual(r.status, 401)
        r = self.client.request("GET", "/v1/admin/users", headers={"Authorization": ADMIN_KEY}, ip="10.41.0.3")
        self.assertEqual(r.status, 401)                     # must be "Bearer <key>"

    def admin_calls(self):
        uid = self.priya_id
        return [("GET", "/v1/admin/users", None),
                ("GET", f"/v1/admin/users/{uid}", None),
                ("GET", f"/v1/admin/users/{uid}/features", None),
                ("GET", "/v1/admin/email-failures", None),
                ("POST", f"/v1/admin/users/{uid}/revoke", {"revoked": True}),
                ("POST", f"/v1/admin/users/{uid}/reset-computer", None)]

    def test_every_admin_call_needs_the_key_and_changes_nothing_without_it(self):
        refused = {"error": "unauthorized", "message": "Admin key missing or wrong."}
        for i, (method, path, body) in enumerate(self.admin_calls()):
            ip = f"10.43.0.{i}"
            tries = [self.client.request(method, path, body, ip=ip),                              # no key
                     self.client.admin(method, path, body, key="wrong", ip=ip),                   # wrong key
                     self.client.admin(method, path, body, key=ADMIN_KEY + "x", ip=ip),           # nearly right
                     self.client.request(method, path, body, headers={"Authorization": ADMIN_KEY}, ip=ip),
                     self.client.request(method, path, body, headers={"X-Admin-Key": ADMIN_KEY}, ip=ip)]
            for r in tries:
                self.assertEqual((r.status, r.json()), (401, refused), f"{method} {path}")
                self.assertNotIn("priya", r.text.lower())
        # The refused revoke and reset-computer did nothing.
        rec = self.app.state.licensing.record(engine.read_token(self.priya["token"])["id"])
        self.assertEqual(self.app.state.licensing.status(rec), "active")
        self.assertEqual(rec["machine_id"], "a" * 32)
        # And with the right key, every call works.
        for method, path, body in self.admin_calls():
            self.assertEqual(self.client.admin(method, path, body, ip="10.43.1.1").status, 200, f"{method} {path}")

    def test_lockout_after_ten_wrong_keys(self):
        for _ in range(10):
            self.assertEqual(self.client.admin("GET", "/v1/admin/users", key="nope", ip="10.42.0.1").status, 401)
        r = self.client.admin("GET", "/v1/admin/users", ip="10.42.0.1")         # even the right key
        self.assertEqual(r.status, 429)
        self.assertEqual(r.json()["error"], "rate_limited")
        self.assertEqual(self.client.admin("GET", "/v1/admin/users", ip="10.42.0.2").status, 200)

    def test_list(self):
        r = self.client.admin("GET", "/v1/admin/users")
        self.assertEqual(r.status, 200)
        users = r.json()["users"]
        self.assertEqual([u["name"] for u in users], ["Rahul Mehta", "Priya Shah"])   # newest first
        rahul, priya = users
        self.assertEqual(rahul["last_used"], None)
        self.assertEqual(rahul["top_features"], [])
        self.assertEqual(rahul["licence_status"], "not_activated")
        self.assertEqual(priya["email"], "priya@example.com")
        self.assertEqual(priya["joined_at"], "2026-11-01T10:00:00Z")
        self.assertEqual(priya["last_used"], "2026-09-21T08:00:00Z")
        self.assertEqual(priya["licence_status"], "active")
        self.assertEqual(priya["top_features"], [
            {"feature": "projects", "label": "Projects", "uses": 42},
            {"feature": "crm", "label": "CRM", "uses": 7},          # tie with notes: A to Z
            {"feature": "notes", "label": "Notes", "uses": 7},
        ])
        self.assertEqual(set(priya), {"id", "name", "email", "joined_at", "last_used", "licence_status",
                                      "top_features", "feature_count", "total_uses", "status", "approved_at",
                                      "modules", "updates", "computer"})
        self.assertEqual(priya["feature_count"], 5)
        self.assertEqual(r.json()["feature_totals"][0], {"feature": "projects", "label": "Projects", "uses": 42})
        self.assertNotIn("app_open", [f["feature"] for f in r.json()["feature_totals"]])
        self.assertEqual(priya["total_uses"], 59)

    def test_one_user_and_features(self):
        r = self.client.admin("GET", f"/v1/admin/users/{self.priya_id}/features")
        feats = r.json()["features"]
        self.assertEqual([f["feature"] for f in feats], ["app_open", "projects", "crm", "notes", "calendar", "course_studio"])
        self.assertEqual(feats[-1]["label"], "Course studio")
        self.assertEqual(feats[0], {"feature": "app_open", "label": "Opened The Den", "uses": 99,
                                    "last_used": "2026-09-21T08:00:00Z"})
        r = self.client.admin("GET", f"/v1/admin/users/{self.priya_id}")
        self.assertEqual(r.status, 200)
        self.assertEqual(r.json()["user"]["name"], "Priya Shah")
        self.assertEqual(r.json()["features"], feats)

    def test_unknown_user(self):
        for path in ("/v1/admin/users/999", "/v1/admin/users/abc", "/v1/admin/users/999/features", "/v1/admin/users/-1/features"):
            r = self.client.admin("GET", path)
            self.assertEqual(r.status, 404, path)
            self.assertEqual(r.json(), {"error": "not_found", "message": "No such user."})
        self.assertEqual(self.client.admin("POST", "/v1/admin/users/999/revoke", {"revoked": True}).status, 404)
        self.assertEqual(self.client.admin("POST", "/v1/admin/users/999/reset-computer").status, 404)

    def test_revoke_and_restore(self):
        path = f"/v1/admin/users/{self.priya_id}/revoke"
        for bad in ({}, {"revoked": "yes"}, {"revoked": 1}, {"revoked": True, "x": 1}, None):
            self.assertEqual(self.client.admin("POST", path, bad).status, 400, bad)
        r = self.client.admin("POST", path, {"revoked": True})
        self.assertEqual((r.status, r.json()), (200, {"ok": True}))
        check = lambda: self.client.post("/den-license/v1/check", {"token": self.priya["token"], "machine": "a" * 32, "version": ""}).json()  # noqa: E731
        self.assertEqual(check()["reason"], "revoked")
        users = {u["id"]: u for u in self.client.admin("GET", "/v1/admin/users").json()["users"]}
        self.assertEqual(users[self.priya_id]["licence_status"], "revoked")
        self.client.admin("POST", path, {"revoked": False})
        self.assertTrue(check()["valid"])

    def test_reset_computer(self):
        path = f"/v1/admin/users/{self.priya_id}/reset-computer"
        check = lambda m: self.client.post("/den-license/v1/check", {"token": self.priya["token"], "machine": m, "version": ""}).json()  # noqa: E731
        self.assertEqual(check("b" * 32)["reason"], "machine")
        self.assertEqual(self.client.admin("POST", path, {"x": 1}).status, 400)
        self.assertEqual(self.client.admin("POST", path).json(), {"ok": True})
        self.assertEqual(self.client.admin("POST", path, {}).status, 200)
        self.assertTrue(check("b" * 32)["valid"])
        lic_id = engine.read_token(self.priya["token"])["id"]
        self.assertEqual(self.app.state.licensing.record(lic_id)["machine_id"], "b" * 32)


class NoAdminKeyTest(ServerTest):
    env = {"ADMIN_KEY": ""}

    def test_everything_refused(self):
        self.assertEqual(self.client.admin("GET", "/v1/admin/users", key="").status, 401)
        self.assertEqual(self.client.admin("GET", "/v1/admin/users", key="anything").status, 401)
        self.new_user()
        uid = self.app.state.db.user_by_email("priya@example.com")["id"]
        for method, path, body in (("GET", "/v1/admin/email-failures", None),
                                   ("POST", f"/v1/admin/users/{uid}/revoke", {"revoked": True}),
                                   ("POST", f"/v1/admin/users/{uid}/reset-computer", None)):
            self.assertEqual(self.client.admin(method, path, body, key="", ip="10.44.0.1").status, 401, path)
