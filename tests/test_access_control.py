"""modules/access_control: which modules to switch off or back on for a colleague's Den."""

import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("access_control_module", Path(__file__).resolve().parents[1] / "modules/access_control/module.py")
ac = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ac)

MODS = [{"name": n, "enabled": True} for n in ("crm", "notes", "reel_studio", "den_license", "den_updates", "signup_license")]


class Plan(unittest.TestCase):
    def test_everything_allowed_switches_nothing_off(self):
        self.assertEqual(ac.plan("*", MODS, []), ([], []))

    def test_list_switches_the_rest_off_but_never_the_protected_ones(self):
        off, back = ac.plan(["crm"], MODS, [])
        self.assertEqual(off, ["notes", "reel_studio"])
        self.assertEqual(back, [])

    def test_modules_allowed_later_are_switched_back_on(self):
        mods = [dict(m, enabled=m["name"] not in ("notes", "reel_studio")) for m in MODS]
        off, back = ac.plan(["crm", "notes"], mods, ["notes", "reel_studio"])
        self.assertEqual((off, back), ([], ["notes"]))

    def test_all_allowed_again_restores_only_what_we_switched_off(self):
        mods = [dict(m, enabled=m["name"] != "notes") for m in MODS]
        self.assertEqual(ac.plan("*", mods, ["notes"]), ([], ["notes"]))

    def test_a_module_the_person_switched_off_is_left_alone(self):
        mods = [dict(m, enabled=m["name"] != "crm") for m in MODS]
        off, back = ac.plan(["crm", "notes"], mods, [])
        self.assertEqual((off, back), (["reel_studio"], []))

    def test_unknown_rule_does_nothing_harmful(self):
        self.assertEqual(ac.plan(None, MODS, []), ([], []))


if __name__ == "__main__":
    unittest.main()
