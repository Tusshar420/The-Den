"""modules/den_health: reports real problems once, says when they clear, never sends work content."""

import importlib.util
import logging
from datetime import datetime, timedelta, timezone
from unittest import mock

from tests.helpers import ROOT, TestBase

_spec = importlib.util.spec_from_file_location("den_health_module", ROOT / "modules/den_health/module.py")
health = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(health)

CONFIG = {"check_minutes": 5, "min_free_gb": 2, "backup_max_hours": 48, "stuck_hours": 6}


class FakeCtx:
    def __init__(self):
        self.config, self.state = dict(CONFIG), {}
        self.log = logging.getLogger("test.den_health")
        self.commands = {}

    def get_state(self, k, d=None):
        return self.state.get(k, d)

    def set_state(self, k, v):
        self.state[k] = v

    def add_cleanup(self, fn):
        pass

    def register_command(self, name, fn, desc):
        self.commands[name] = fn


class DenHealth(TestBase):
    def setUp(self):
        super().setUp()
        self.ctx = FakeCtx()
        self.mod = health.Module()
        self.mod.initialize(self.ctx)

    def test_no_backup_is_a_problem(self):
        with mock.patch.object(health.den_system, "backup_list", return_value=[]):
            self.assertIn("backup_missing", health.run_checks(CONFIG))

    def test_old_backup_is_a_problem(self):
        old = (datetime.now(timezone.utc) - timedelta(hours=100)).isoformat()
        with mock.patch.object(health.den_system, "backup_list", return_value=[{"name": "x", "at": old}]):
            self.assertIn("backup_old", health.run_checks(CONFIG))

    def test_low_disk_is_a_problem(self):
        with mock.patch.object(health.shutil, "disk_usage", return_value=mock.Mock(free=1e8)):
            self.assertIn("disk", health.run_checks(CONFIG))

    def test_mail_once_then_recovered(self):
        sent = []
        with mock.patch.object(health.den_system, "backup_list", return_value=[]), \
             mock.patch.object(health.mailer, "enabled", return_value=True), \
             mock.patch.object(health.mailer, "configured", return_value=True), \
             mock.patch.object(health.mailer, "send", side_effect=lambda ev, **f: sent.append(f)):
            self.mod.check()
            self.mod.check()                       # same problem: no second email
            self.assertEqual(len(sent), 1)
            fresh = datetime.now(timezone.utc).isoformat()
            with mock.patch.object(health.den_system, "backup_list", return_value=[]):
                pass
        with mock.patch.object(health, "run_checks", return_value={}), \
             mock.patch.object(health.mailer, "enabled", return_value=True), \
             mock.patch.object(health.mailer, "configured", return_value=True), \
             mock.patch.object(health.mailer, "send", side_effect=lambda ev, **f: sent.append(f)):
            self.mod.check()
        self.assertEqual(len(sent), 2)
        self.assertEqual(sent[1]["headline"], "All good again")

    def test_command_returns_json(self):
        with mock.patch.object(health, "run_checks", return_value={}):
            self.assertIn('"healthy": true', self.ctx.commands["health-check"](""))
