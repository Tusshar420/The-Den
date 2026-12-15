import sqlite3

from tests.helpers import ServerTest

EXPECTED = {
    "users": ["id", "name", "email", "joined_at", "licence_id", "status", "approved_at", "pickup", "modules",
              "updates_mode", "updates_upto"],
    "usage": ["user_id", "feature", "uses", "last_used"],
    "mail_failures": ["id", "user_id", "kind", "reason", "attempts", "failed_at", "resolved_at"],
    "kv": ["key", "value"],
}


class PrivacyTest(ServerTest):
    def test_only_the_four_tables_exist(self):
        conn = sqlite3.connect(str(self.settings.db_path))
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertEqual(tables, set(EXPECTED))
        for table, cols in EXPECTED.items():
            self.assertEqual([r[1] for r in conn.execute(f"PRAGMA table_info({table})")], cols)
        conn.close()

    def test_nothing_else_is_stored(self):
        ip = "203.0.113.77"
        lic = self.new_user("Priya Shah", "priya@example.com", ip=ip)
        self.client.post("/den-license/v1/check", {"token": lic["token"], "machine": "a" * 32, "version": "2.1.0"}, ip=ip)
        self.client.post("/v1/usage", {"token": lic["token"], "machine": "a" * 32, "counts": [
            {"feature": "projects", "uses": 3, "last_used": "2026-10-25T09:14:00Z"}]}, ip=ip)
        # A Den trying to send content is refused, and nothing of it lands anywhere.
        r = self.client.post("/v1/usage", {"token": lic["token"], "machine": "a" * 32, "counts": [
            {"feature": "projects", "uses": 3, "last_used": "2026-10-25T09:14:00Z", "chat": "SECRET-CHAT-TEXT"}]}, ip=ip)
        self.assertEqual(r.status, 400)
        self.app.state.db._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")

        conn = sqlite3.connect(str(self.settings.db_path))
        dump = "\n".join(conn.iterdump())
        conn.close()
        self.assertNotIn(ip, dump)
        self.assertNotIn("SECRET-CHAT-TEXT", dump)
        self.assertNotIn(lic["token"], dump)           # the token itself is never stored, only its fields
        raw = b"".join(p.read_bytes() for p in self.tmp.glob("den.db*"))
        self.assertNotIn(ip.encode(), raw)
        self.assertNotIn(b"SECRET-CHAT-TEXT", raw)
