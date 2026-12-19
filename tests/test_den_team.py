"""The Den pro team: the 12 agents in agents.json and their Claude Code twins in modules/agents_hub/den_team."""

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEAM = ["octopus_orchestrator", "project_manager", "project_auditor", "software_architect", "ui_ux_designer",
        "full_stack_developer", "code_reviewer", "qa_engineer", "bug_fixer", "release_manager",
        "memory_manager", "reporting_agent"]
READ_ONLY = {"project_manager", "project_auditor", "software_architect", "ui_ux_designer", "code_reviewer", "reporting_agent"}
NEVER = {"GIT_PUSH", "DEPLOY", "PRODUCTION", "DESTRUCTIVE", "SYSTEM_ADMIN"}


def _hub():
    """modules/agents_hub/module.py, loaded as part of a stand-in package so its `from .catalog` works."""
    import types
    pkg = types.ModuleType("agents_hub_t")
    pkg.__path__ = [str(ROOT / "modules/agents_hub")]
    sys.modules["agents_hub_t"] = pkg
    spec = importlib.util.spec_from_file_location("agents_hub_t.module", ROOT / "modules/agents_hub/module.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class DenTeamTest(unittest.TestCase):
    def setUp(self):
        self.agents = {a["id"]: a for a in json.loads((ROOT / "agents.json").read_text())["agents"]}

    def test_all_twelve_present_and_safe(self):
        from assistant import capabilities as cap
        for aid in TEAM:
            a = self.agents[aid]
            self.assertEqual(a.get("team"), "pro")
            self.assertEqual(a["execution"]["lane"], "agent")
            self.assertTrue(a["instructions"].startswith("You work for Tushar inside The Den."))
            self.assertFalse(NEVER & set(a["permissions"]), aid)
            self.assertTrue(set(a["permissions"]) <= set(cap.CAPABILITIES), aid)
            modes = set(a["execution"]["permission_mode"].values())
            self.assertEqual(modes == {"plan"}, aid in READ_ONLY, aid)

    def test_routing_unchanged(self):
        from octopus import registry
        self.assertEqual(registry.agent_for_category("coding")["id"], "coding")

    def test_every_subagent_file_exists(self):
        for aid in TEAM:
            sub = self.agents[aid]["subagent"]
            f = ROOT / "modules/agents_hub/den_team" / f"{sub}.md"
            if aid == "octopus_orchestrator":
                self.assertFalse(f.exists())
                for other in TEAM[1:]:
                    self.assertIn(self.agents[other]["subagent"], self.agents[aid]["instructions"])
                continue
            self.assertTrue(f.read_text().startswith(f"---\nname: {sub}\n"), sub)

    def test_install_never_overwrites(self):
        hub = _hub()
        with tempfile.TemporaryDirectory() as t:
            on, off = Path(t) / "on", Path(t) / "off"
            off.mkdir()
            (off / "den-forge.md").write_text("switched off")
            first = hub.install_team(on_dir=on, off_dir=off)
            self.assertEqual(len(first), 10)
            self.assertNotIn("den-forge", first)
            (on / "den-atlas.md").write_text("my edit")
            self.assertEqual(hub.install_team(on_dir=on, off_dir=off), [])
            self.assertEqual((on / "den-atlas.md").read_text(), "my edit")


if __name__ == "__main__":
    unittest.main()
