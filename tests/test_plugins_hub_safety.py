"""modules/plugins_hub: a settings file that cannot be read is never rewritten."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from tests.helpers import ROOT

_spec = importlib.util.spec_from_file_location("plugins_hub_module", ROOT / "modules/plugins_hub/module.py")
hub = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hub)


class SetOn(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        (base / "plugins").mkdir()
        self.settings = base / "settings.json"
        installed = base / "plugins" / "installed_plugins.json"
        installed.write_text(json.dumps({"plugins": {"a@b": [{}]}}))
        for name, value in (("SETTINGS", self.settings), ("INSTALLED", installed)):
            old = getattr(hub, name)
            setattr(hub, name, value)
            self.addCleanup(setattr, hub, name, old)
        self.mod = hub.Module()

    def test_broken_settings_file_is_left_alone(self):
        broken = '{"hooks": {"a": 1},}'
        self.settings.write_text(broken)
        r = self.mod.set_on({"id": "a@b", "on": True})
        self.assertIn("error", r)
        self.assertEqual(self.settings.read_text(), broken)

    def test_good_file_keeps_other_settings_and_a_backup(self):
        self.settings.write_text(json.dumps({"model": "x", "enabledPlugins": {}}))
        self.mod.list = lambda: {}
        self.mod.set_on({"id": "a@b", "on": True})
        data = json.loads(self.settings.read_text())
        self.assertEqual((data["model"], data["enabledPlugins"]["a@b"]), ("x", True))
        self.assertTrue(self.settings.with_name("settings.json.den-backup").exists())

    def test_string_false_is_off(self):
        self.settings.write_text("{}")
        self.mod.list = lambda: {}
        self.mod.set_on({"id": "a@b", "on": "false"})
        self.assertIs(json.loads(self.settings.read_text())["enabledPlugins"]["a@b"], False)
