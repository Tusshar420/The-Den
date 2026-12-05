from datetime import datetime, timedelta, timezone

import license as engine
from tests.helpers import ServerTest

MACHINE = "c" * 32


def ts(days: float = 0) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


class UsageTest(ServerTest):
    def setUp(self):
        super().setUp()
        self.token = self.new_user()["token"]
        self.uid = self.app.state.db.user_by_email("priya@example.com")["id"]

    def send(self, counts, token=None, machine=MACHINE, ip="10.30.0.1", **extra):
        body = {"token": token or self.token, "machine": machine, "counts": counts, **extra}
        return self.client.post("/v1/usage", body, ip=ip)

    def stored(self) -> dict:
        return {r["feature"]: (r["uses"], r["last_used"]) for r in self.app.state.db.usage_for(self.uid)}

    def test_stores_counts(self):
        r = self.send([{"feature": "projects", "uses": 42, "last_used": "2026-10-25T09:14:00Z"},
                       {"feature": "app_open", "uses": 7, "last_used": "2026-10-24T16:02:00Z"}])
        self.assertEqual(r.status, 200, r.text)
        self.assertEqual(r.json(), {"ok": True, "stored": 2})
        self.assertEqual(self.stored(), {"projects": (42, "2026-10-25T09:14:00Z"),
                                         "app_open": (7, "2026-10-24T16:02:00Z")})

    def test_keeps_the_larger_count_and_the_later_time(self):
        self.send([{"feature": "crm", "uses": 10, "last_used": "2026-10-21T10:00:00Z"}])
        self.send([{"feature": "crm", "uses": 3, "last_used": "2026-10-19T10:00:00Z"}])     # reinstall
        self.assertEqual(self.stored()["crm"], (10, "2026-10-21T10:00:00Z"))
        self.send([{"feature": "crm", "uses": 12, "last_used": "2026-10-22T08:00:00Z"}])
        self.assertEqual(self.stored()["crm"], (12, "2026-10-22T08:00:00Z"))

    def test_empty_list_is_fine(self):
        self.assertEqual(self.send([]).json(), {"ok": True, "stored": 0})

    def test_rejects_anything_but_the_exact_shape(self):
        good = {"feature": "projects", "uses": 1, "last_used": "2026-10-25T09:14:00Z"}
        bad_rows = [
            dict(good, chat="secret words"),                       # extra field in a row
            {"feature": "projects", "uses": 1},                     # missing field
            dict(good, feature="Projects"),                         # capitals
            dict(good, feature="my project/notes.txt"),             # free text / paths
            dict(good, feature="_x"),
            dict(good, feature="x" * 61),
            dict(good, uses=True),                                  # bool is not a number here
            dict(good, uses=1.5),
            dict(good, uses="3"),
            dict(good, uses=-1),
            dict(good, uses=10_000_001),
            dict(good, last_used="2026-10-25 09:14:00"),
            dict(good, last_used="2026-10-25T09:14:00.123Z"),
            dict(good, last_used="2026-13-45T09:14:00Z"),
            dict(good, last_used=ts(2)),                            # more than a day ahead
            "projects",
        ]
        for row in bad_rows:
            r = self.send([row])
            self.assertEqual(r.status, 400, row)
            self.assertEqual(r.json(), {"ok": False, "reason": "bad_request"})
        self.assertEqual(self.send([good, good]).status, 400)                   # duplicate feature
        self.assertEqual(self.send([good], files=["a.txt"]).status, 400)        # extra top-level field
        self.assertEqual(self.send([dict(good, feature=f"f{i}") for i in range(201)]).status, 400)
        self.assertEqual(self.send("not a list").status, 400)
        self.assertEqual(self.client.post("/v1/usage", {"token": self.token, "counts": []}).status, 400)
        self.assertEqual(self.stored(), {})
        self.assertEqual(self.send([dict(good, uses=10_000_000, last_used=ts(0.5))]).status, 200)

    def test_work_content_is_refused_and_never_stored(self):
        good = {"feature": "projects", "uses": 1, "last_used": "2026-10-25T09:14:00Z"}
        secret = "Client ACME owes 40k - private chat text"
        attempts = [
            {"content": secret},                                    # extra top-level fields
            {"chat": secret},
            {"chats": [secret]},
            {"files": ["/Users/priya/clients/acme.pdf"]},
        ]
        for extra in attempts:
            r = self.send([good], **extra)
            self.assertEqual((r.status, r.json()), (400, {"ok": False, "reason": "bad_request"}), extra)
        for field in ("content", "chat", "text", "project", "path"):    # extra field inside a row
            r = self.send([dict(good, **{field: secret})])
            self.assertEqual((r.status, r.json()), (400, {"ok": False, "reason": "bad_request"}), field)
        r = self.send([dict(good, feature=secret)])                      # content hidden in the feature name
        self.assertEqual(r.status, 400)

        self.assertEqual(self.stored(), {})        # one bad row means nothing from that upload is kept
        db = self.app.state.db._conn
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        dump = "\n".join(db.iterdump())
        for word in ("ACME", "private chat", "acme.pdf"):
            self.assertNotIn(word, dump)

    def test_rate_limited_per_ip(self):
        for _ in range(300):                       # 300 in 10 minutes from one address is allowed
            self.assertEqual(self.client.post("/v1/usage", raw=b"", ip="10.31.0.1").status, 400)
        r = self.send([], ip="10.31.0.1")          # the 301st is refused, even a good one
        self.assertEqual((r.status, r.json()), (429, {"ok": False, "reason": "rate_limited"}))
        self.assertEqual(self.send([], ip="10.31.0.2").status, 200)    # another address is fine

    def test_200_rows_is_the_limit(self):
        rows = [{"feature": f"f{i}", "uses": i, "last_used": "2026-10-25T09:14:00Z"} for i in range(200)]
        self.assertEqual(self.send(rows).json(), {"ok": True, "stored": 200})

    def test_licence_problems_are_401(self):
        lic = self.app.state.licensing
        lic_id = engine.read_token(self.token)["id"]
        row = [{"feature": "crm", "uses": 1, "last_used": "2026-10-25T09:14:00Z"}]
        # Usage does not lock the machine...
        self.assertEqual(self.send(row, machine="z" * 32).status, 200)
        self.assertIsNone(lic.record(lic_id)["machine_id"])
        # ...but once a check-in locked it, another machine is refused.
        self.client.post("/den-license/v1/check", {"token": self.token, "machine": MACHINE, "version": "1"})
        r = self.send(row, machine="z" * 32)
        self.assertEqual((r.status, r.json()), (401, {"ok": False, "reason": "machine"}))
        lic.revoke(lic_id, True)
        r = self.send(row)
        self.assertEqual((r.status, r.json()), (401, {"ok": False, "reason": "revoked"}))
        ghost = lic.manager.create("Ghost")[1]
        lic.remove(engine.read_token(ghost)["id"])
        r = self.send(row, token=ghost)
        self.assertEqual((r.status, r.json()), (401, {"ok": False, "reason": "unknown"}))

    def test_forged_token_is_400(self):
        r = self.send([], token="bm90IGEgdG9rZW4=")
        self.assertEqual(r.status, 400)

    def test_too_large(self):
        r = self.client.post("/v1/usage", raw=b"{" + b" " * (64 * 1024) + b"}")
        self.assertEqual(r.status, 413)
        self.assertEqual(r.json(), {"ok": False, "reason": "too_large"})

    def test_rate_limited_per_licence(self):
        for _ in range(20):
            self.assertEqual(self.send([]).status, 200)
        r = self.send([])
        self.assertEqual((r.status, r.json()), (429, {"ok": False, "reason": "rate_limited"}))
