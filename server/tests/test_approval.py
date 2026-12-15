"""Sign-ups wait for the owner; the owner approves and sets what each person may use."""

import hashlib
import unittest

from tests.helpers import ServerTest


class Approval(ServerTest):
    env = {"REQUIRE_APPROVAL": "1"}

    def waiting(self, email="sam@example.com"):
        r = self.signup("Sam Lee", email)
        self.assertEqual(r.status, 202, r.text)
        return r.json()

    def user_id(self, email="sam@example.com"):
        users = self.client.admin("GET", "/v1/admin/users").json()["users"]
        return next(u["id"] for u in users if u["email"] == email)

    def test_signup_waits_and_sends_no_licence(self):
        body = self.waiting()
        self.assertEqual(body["status"], "pending")
        self.assertNotIn("licence", body)
        self.assertEqual(self.mailer.sent, [])
        u = self.client.admin("GET", "/v1/admin/users").json()["users"][0]
        self.assertEqual((u["status"], u["licence_status"]), ("pending", "pending"))

    def test_status_is_pending_until_approved_then_gives_the_licence(self):
        rid = self.waiting()["request_id"]
        r = self.client.post("/v1/signup/status", {"request_id": rid})
        self.assertEqual(r.json()["status"], "pending")
        ok = self.client.admin("POST", f"/v1/admin/users/{self.user_id()}/approve")
        self.assertEqual(ok.status, 200, ok.text)
        self.assertEqual(len(self.mailer.sent), 1)             # the licence email goes out on approval
        got = self.client.post("/v1/signup/status", {"request_id": rid}).json()
        self.assertEqual(got["status"], "approved")
        self.assertEqual(got["licence"]["token"], self.mailer.sent[0]["token"])

    def test_wrong_or_unknown_secret_learns_nothing(self):
        self.waiting()
        self.assertEqual(self.client.post("/v1/signup/status", {"request_id": "x" * 30}).json()["status"], "unknown")
        self.assertEqual(self.client.post("/v1/signup/status", {"request_id": "short"}).status, 400)

    def test_second_signup_while_waiting_does_not_hand_out_a_secret(self):
        self.waiting()
        again = self.signup("Sam Lee", "sam@example.com", ip="10.2.2.2")
        self.assertEqual(again.status, 202)
        self.assertNotIn("request_id", again.json())

    def test_owner_can_fetch_the_key_only_after_approving(self):
        self.waiting()
        uid = self.user_id()
        self.assertEqual(self.client.admin("GET", f"/v1/admin/users/{uid}/licence").status, 400)
        self.client.admin("POST", f"/v1/admin/users/{uid}/approve")
        got = self.client.admin("GET", f"/v1/admin/users/{uid}/licence")
        self.assertEqual(got.json()["token"], self.mailer.sent[0]["token"])
        self.assertEqual(self.client.get(f"/v1/admin/users/{uid}/licence").status, 401)

    def test_reject(self):
        rid = self.waiting()["request_id"]
        self.assertEqual(self.client.admin("POST", f"/v1/admin/users/{self.user_id()}/reject").status, 200)
        self.assertEqual(self.client.post("/v1/signup/status", {"request_id": rid}).json()["status"], "rejected")
        self.assertEqual(self.signup("Sam Lee", "sam@example.com", ip="10.3.3.3").status, 403)
        self.assertEqual(self.mailer.sent, [])

    def test_approving_twice_sends_one_email(self):
        self.waiting()
        uid = self.user_id()
        self.client.admin("POST", f"/v1/admin/users/{uid}/approve")
        again = self.client.admin("POST", f"/v1/admin/users/{uid}/approve")
        self.assertTrue(again.json()["already"])
        self.assertEqual(len(self.mailer.sent), 1)

    def test_admin_calls_need_the_key(self):
        self.waiting()
        uid = self.user_id()
        for path in ("approve", "reject", "access"):
            self.assertEqual(self.client.post(f"/v1/admin/users/{uid}/{path}", {}).status, 401)

    def test_access_rules_ride_on_the_checkin(self):
        rid = self.waiting()["request_id"]
        uid = self.user_id()
        self.client.admin("POST", f"/v1/admin/users/{uid}/approve")
        r = self.client.admin("POST", f"/v1/admin/users/{uid}/access",
                              {"modules": ["crm", "notes"], "updates": {"mode": "upto", "upto": "2.1.0"}})
        self.assertEqual(r.status, 200, r.text)
        token = self.client.post("/v1/signup/status", {"request_id": rid}).json()["licence"]["token"]
        res = self.client.post("/den-license/v1/check", {"token": token, "machine": "m1", "version": "2.1.0"}).json()
        self.assertTrue(res["valid"])
        self.assertEqual(res["modules"], ["crm", "notes"])
        self.assertEqual(res["updates"], {"mode": "upto", "upto": "2.1.0"})
        listed = self.client.admin("GET", "/v1/admin/users").json()["users"][0]
        self.assertEqual(listed["modules"], ["crm", "notes"])

    def test_access_defaults_to_everything(self):
        rid = self.waiting()["request_id"]
        self.client.admin("POST", f"/v1/admin/users/{self.user_id()}/approve")
        token = self.client.post("/v1/signup/status", {"request_id": rid}).json()["licence"]["token"]
        res = self.client.post("/den-license/v1/check", {"token": token, "machine": "m1", "version": "1"}).json()
        self.assertEqual((res["modules"], res["updates"]["mode"]), ("*", "all"))

    def test_access_rejects_bad_input(self):
        self.waiting()
        uid = self.user_id()
        for body in ({}, {"modules": "crm"}, {"modules": ["../x"]}, {"updates": {"mode": "upto"}},
                     {"updates": {"mode": "upto", "upto": "abc"}}, {"updates": {"mode": "sometimes"}}, {"other": 1}):
            r = self.client.admin("POST", f"/v1/admin/users/{uid}/access", body)
            self.assertEqual(r.status, 400, body)

    def test_old_users_stay_approved_when_the_columns_are_added(self):
        import sqlite3
        import tempfile
        from pathlib import Path
        from db import Database
        path = Path(tempfile.mkdtemp()) / "old.db"
        con = sqlite3.connect(path)
        con.executescript("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,"
                          " joined_at TEXT NOT NULL, licence_id TEXT NOT NULL UNIQUE);"
                          "INSERT INTO users VALUES (1,'Old','old@example.com','2026-01-01T00:00:00Z','abc');")
        con.commit()
        con.close()
        db = Database(path)
        row = db.user_by_id(1)
        self.assertEqual((row["status"], row["modules"], row["updates_mode"]), ("approved", "*", "all"))
        db.close()


class NoApproval(ServerTest):
    def test_switching_approval_off_keeps_the_old_instant_licence(self):
        self.assertEqual(self.signup().status, 201)


if __name__ == "__main__":
    unittest.main()
