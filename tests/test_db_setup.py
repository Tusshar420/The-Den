"""db.get_conn(): a database that fails to set up is not handed out half-made, and the next call tries again."""

import sqlite3
from unittest import mock

import db
from tests.helpers import TestBase


class SetUp(TestBase):
    def test_failed_set_up_is_not_kept_and_is_retried(self):
        db._conn = None
        with mock.patch.object(db, "_migrate", side_effect=sqlite3.OperationalError("disk full")):
            with self.assertLogs("the-den.db", "ERROR"):
                with self.assertRaises(sqlite3.OperationalError):
                    db.get_conn()
        self.assertIsNone(db._conn)
        conn = db.get_conn()                       # next call works and the tables exist
        self.assertIsNotNone(conn.execute("SELECT count(*) FROM tasks").fetchone())

    def test_database_uses_wal(self):
        self.assertEqual(db.get_conn().execute("PRAGMA journal_mode").fetchone()[0].lower(), "wal")
