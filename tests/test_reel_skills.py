"""Reel Skills (modules/reel_skills): plan cleaning, timing from voice clips, schedules, the skills list and commands."""

import importlib.util
import json
import logging
import math
import struct
import sys
import tempfile
import types
import unittest
import wave
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "modules" / "reel_skills"


def _load():
    pkg = types.ModuleType("reel_skills_t")
    pkg.__path__ = [str(ROOT)]
    sys.modules["reel_skills_t"] = pkg
    mods = {}
    for name in ("editorial", "module"):
        spec = importlib.util.spec_from_file_location(f"reel_skills_t.{name}", ROOT / f"{name}.py")
        m = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = m
        spec.loader.exec_module(m)
        mods[name] = m
    return mods["editorial"], mods["module"]


editorial, module = _load()

PLAN = {"title": "T", "caption": "c", "hashtags": ["#a", "b"], "kicker": "k", "signoff": "s", "scenes": [
    {"type": "hook", "label": "L", "big": "3", "unit": "सेकंड", "pill": "स्किप?", "lines": ["एक", "दो"]},
    {"type": "nonsense", "text": "x", "lines": ["तीन"]},
    {"type": "boxes", "title": "चार डिब्बे", "items": ["a", "b", "c", "d", "e"], "lines": ["चार", "पाँच"], "step": {"n": "01", "label": "x"}},
    {"type": "example", "vague": "v", "concrete": "c", "value": "18,250", "lines": ["छह", "सात"]},
    {"type": "checklist", "title": "t", "items": ["a", "b", "c"], "lines": ["आठ", "नौ"]},
    {"type": "statement", "lines": []}]}


def _wav(path: Path, seconds: float) -> Path:
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(i / 20))) for i in range(int(48000 * seconds))))
    return path


class PlanTests(unittest.TestCase):
    def test_clean_plan(self):
        p = editorial.clean_plan(PLAN)
        self.assertEqual([s["type"] for s in p["scenes"]], ["hook", "statement", "boxes", "example", "checklist"])
        self.assertEqual(len(p["scenes"][2]["items"]), 4)
        self.assertEqual(p["scenes"][3]["value"], 18250.0)
        self.assertEqual(p["hashtags"], ["a", "b"])

    def test_too_short_plan_refused(self):
        with self.assertRaises(editorial.EngineError):
            editorial.clean_plan({"scenes": [{"type": "hook", "lines": ["x"]}]})

    def test_clip_keeps_whole_words(self):
        self.assertEqual(editorial._s("one two three four five", 12), "one two")
        self.assertEqual(editorial._s("“शुक्रवार तक फ़ैसला”", 24), "“शुक्रवार तक फ़ैसला”")

    def test_prompt_mentions_language_and_avoid(self):
        system, user = editorial.plan_prompt("emails", "Hindi", "light", ["Old one"])
        self.assertIn("Language: Hindi", system)
        self.assertIn("Old one", user)


class TimingTests(unittest.TestCase):
    def test_spec_from_measured_clips(self):
        ff = editorial.find_ffmpeg()
        if not ff:
            self.skipTest("no ffmpeg")
        probe = str(Path(ff).with_name("ffprobe"))
        plan = editorial.clean_plan(PLAN)
        with tempfile.TemporaryDirectory() as d:
            n = sum(len(s["lines"]) for s in plan["scenes"])
            clips = [_wav(Path(d) / f"{i}.wav", 1.0 + 0.1 * i) for i in range(n)]
            spec = editorial.build_spec(plan, clips, probe, "Hindi")
        sc = spec["scenes"]
        self.assertEqual(sc[0]["start_frame"], 0)
        for a, b in zip(sc, sc[1:]):
            self.assertEqual(a["start_frame"] + a["duration_frames"], b["start_frame"])
        self.assertEqual(sc[-1]["start_frame"] + sc[-1]["duration_frames"], spec["format"]["duration_frames"])
        ph = spec["phrases"]
        for a, b in zip(ph, ph[1:]):
            self.assertLessEqual(a["start_frame"] + a["duration_frames"], b["start_frame"])
        self.assertEqual(len(spec["mouth_envelope"]), spec["format"]["duration_frames"])
        self.assertEqual(len(sc[-1]["ticks"]), 3)
        self.assertEqual(sc[2]["reveal"], ph[4]["start_frame"])  # boxes appear on the 2nd line
        cues = editorial.sfx_cues(spec)
        self.assertEqual(sum(1 for c in cues if c[0] == "knock.wav"), 4)
        self.assertEqual(cues[-1][0], "chime.wav")


class FakeCtx:
    def __init__(self):
        self.state, self.commands = {}, {}
        self.config = {"model": "x", "soundbox_url": "http://127.0.0.1:1", "agent_project": "General", "max_kept": 80}
        self.log = logging.getLogger("test-reel-skills")

    def get_state(self, k):
        return json.loads(json.dumps(self.state.get(k))) if k in self.state else None

    def set_state(self, k, v):
        self.state[k] = json.loads(json.dumps(v))

    def register_command(self, name, fn, desc):
        self.commands[name] = fn


class ModuleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.old = (module.SKILLS_DIR, module.STATIC, module.WORK)
        module.SKILLS_DIR, module.STATIC, module.WORK = t / "skills", t / "static", t / "work"
        for name in ("hyperframes", "watch"):
            (t / "skills" / name).mkdir(parents=True)
            (t / "skills" / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: makes a video\n---\n")
        (t / "static" / "editorial-avatar-reels").mkdir(parents=True)
        (t / "static" / "editorial-avatar-reels" / "example-4-dibbe.mp4").write_bytes(b"x")
        self.ctx = FakeCtx()
        self.m = module.Module()
        self.m.initialize(self.ctx)
        # never queue a real Claude Code task from a test
        self.m._start_agent = lambda item: self.m._update(item["id"], status="making", task_id=0)

    def tearDown(self):
        module.SKILLS_DIR, module.STATIC, module.WORK = self.old
        self.tmp.cleanup()

    def cmd(self, _command, **kw):
        return self.ctx.commands[_command](json.dumps(kw))

    def test_agent_progress_says_waiting_then_working(self):
        from datetime import datetime, timedelta
        self.m._model = lambda: {"id": "x"}
        self.cmd("reelskills-make", skill="hyperframes", topic="pockets")
        item = next(x for x in self.m._made() if x["skill"] == "hyperframes")
        self.m._agent_progress(item, "queued")
        item = next(x for x in self.m._made() if x["id"] == item["id"])
        self.assertIn("Waiting its turn", item["message"])
        item["started"] = (datetime.now() - timedelta(minutes=20)).isoformat(timespec="seconds")
        self.m._agent_progress(item, "running")
        item = next(x for x in self.m._made() if x["id"] == item["id"])
        self.assertIn("working on it", item["message"])
        self.assertAlmostEqual(item["progress"], 0.5, places=2)

    def test_bundled_skill_installed_with_example(self):
        self.assertTrue((module.SKILLS_DIR / "editorial-avatar-reels" / "SKILL.md").exists())
        self.m._model = lambda: {"id": "x"}
        st = self.cmd("reelskills-status")
        names = [s["name"] for s in st["skills"]]
        self.assertEqual(names, ["editorial-avatar-reels", "hyperframes", "expressive-reel-studio"])
        self.assertTrue((module.SKILLS_DIR / "expressive-reel-studio" / "config" / "modes.json").exists())
        self.assertEqual(len(st["skills"][0]["examples"]), 1)
        self.assertIn("watch", [o["name"] for o in st["other"]])

    def test_example_cannot_be_deleted(self):
        self.assertIn("error", self.cmd("reelskills-delete", id="example-4-dibbe"))

    def test_make_queues_builtin_reel(self):
        self.m._model = lambda: {"id": "x"}
        self.assertIn("error", self.cmd("reelskills-make", skill="editorial-avatar-reels", topic=""))
        self.assertIn("error", self.cmd("reelskills-make", skill="not-a-skill", topic="x"))
        st = self.cmd("reelskills-make", skill="editorial-avatar-reels", topic="Email tips", language="English")
        made = st["skills"][0]["made"]
        self.assertEqual(made[0]["status"], "queued")
        self.assertEqual(made[0]["language"], "English")

    def test_schedule_needs_theme_and_computes_next(self):
        self.assertIn("error", self.cmd("reelskills-schedule", skill="editorial-avatar-reels", on=True))
        self.m._model = lambda: {"id": "x"}
        st = self.cmd("reelskills-schedule", skill="editorial-avatar-reels", on=True, every="weekly", hour=9,
                      topics="one\n\ntwo", theme="office tips")
        s = st["skills"][0]["schedule"]
        self.assertEqual(s["topics"], ["one", "two"])
        nxt = datetime.fromisoformat(s["next"])
        self.assertEqual(nxt.hour, 9)
        self.assertGreater(nxt, datetime.now() - timedelta(minutes=1))

    def test_due_schedule_queues_first_topic(self):
        self.m._model = lambda: {"id": "x"}
        self.cmd("reelskills-schedule", skill="editorial-avatar-reels", on=True, topics="first\nsecond", hour=9)
        sc = self.ctx.get_state("schedules")
        sc["editorial-avatar-reels"]["since"] = (datetime.now() - timedelta(days=2)).isoformat(timespec="seconds")
        self.ctx.set_state("schedules", sc)
        self.m._due()
        made = [m for m in self.ctx.get_state("made") if m.get("auto")]
        self.assertEqual([m["topic"] for m in made], ["first"])
        self.assertEqual(self.ctx.get_state("schedules")["editorial-avatar-reels"]["topics"], ["second"])
        self.m._due()  # not due again until tomorrow
        self.assertEqual(len([m for m in self.ctx.get_state("made") if m.get("auto")]), 1)

    def test_agent_prompt_sets_folder_and_rules(self):
        p = module.agent_prompt("hyperframes", "", "office tips", "Hindi", "", Path("/tmp/x"), ["Old"])
        self.assertIn("/tmp/x", p)
        self.assertIn("final.mp4", p)
        self.assertIn("office tips", p)
        self.assertIn("Old", p)
        self.assertIn("spend money", p)


    def test_levels_for_expressive_reel_studio(self):
        self.m._model = lambda: {"id": "x"}
        st = self.cmd("reelskills-status")
        ers = next(k for k in st["skills"] if k["name"] == "expressive-reel-studio")
        self.assertEqual([l["id"] for l in ers["levels"]], ["low", "normal", "best"])
        self.assertEqual(ers["default_level"], "normal")
        # the level picked is kept with the reel; an unknown one falls back to Normal; skills without levels get none
        self.cmd("reelskills-make", skill="expressive-reel-studio", topic="pockets", level="Best")
        item = next(x for x in self.m._made() if x["skill"] == "expressive-reel-studio")
        self.assertEqual(item["level"], "best")
        self.assertEqual(self.m._level("expressive-reel-studio", "huge"), "normal")
        self.assertEqual(self.m._level("hyperframes", "best"), "")
        # automatic reels keep their own level and use it
        self.cmd("reelskills-schedule", skill="expressive-reel-studio", on=True, topics="t1", hour=9, level="low")
        self.assertEqual(self.ctx.get_state("schedules")["expressive-reel-studio"]["level"], "low")

    def test_agent_prompt_has_mode_line(self):
        p = module.agent_prompt("expressive-reel-studio", "x", "", "Hindi", "", Path("/tmp/x"), [], "best")
        self.assertIn("Mode: Best", p)
        self.assertNotIn("Mode:", module.agent_prompt("hyperframes", "x", "", "Hindi", "", Path("/tmp/x"), []))


class AddSkillTests(ModuleTests):
    SKILL = "---\nname: Whiteboard Reels\ndescription: Hand-drawn whiteboard reels.\n---\n\n# Whiteboard reels\n\nDraw simple diagrams in black marker and render final.mp4.\n"

    def setUp(self):
        super().setUp()
        self.m._model = lambda: {"id": "x"}
        self.m.ask = lambda system, prompt: {"label": "Whiteboard reels", "icon": "✍️", "what": "Hand-drawn diagrams",
                                              "good_for": "Explainers", "description": "Hand-drawn reels", "makes_video": True}

    def test_paste_adds_skill_with_front_matter(self):
        r = self.cmd("reelskills-skill-add", content=self.SKILL)
        self.assertEqual(r["added"], "whiteboard-reels")
        text = (module.SKILLS_DIR / "whiteboard-reels" / "SKILL.md").read_text()
        self.assertTrue(text.startswith("---\nname: whiteboard-reels\n"))
        self.assertIn("whiteboard-reels", [k["name"] for k in r["skills"]])
        made = self.cmd("reelskills-make", skill="whiteboard-reels", topic="x")
        self.assertEqual([m["status"] for k in made["skills"] if k["name"] == "whiteboard-reels" for m in k["made"]], ["making"])

    def test_paste_without_front_matter_gets_one(self):
        r = self.cmd("reelskills-skill-add", content="# Cut-out paper reels\n\nUse coloured paper shapes, stop-motion feel, render final.mp4.", name="Paper Cutout")
        text = (module.SKILLS_DIR / "paper-cutout" / "SKILL.md").read_text()
        self.assertTrue(text.startswith("---\nname: paper-cutout\ndescription: Hand-drawn reels\n---"))

    def test_clash_with_existing_skill_refused(self):
        self.assertIn("error", self.cmd("reelskills-skill-add", content=self.SKILL, name="hyperframes"))
        self.assertIn("error", self.cmd("reelskills-skill-add", content="too short"))

    def test_zip_upload_and_unsafe_zip(self):
        import base64, io, zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("whiteboard/SKILL.md", self.SKILL)
            z.writestr("whiteboard/references/look.md", "colours")
            z.writestr("__MACOSX/whiteboard/._SKILL.md", "junk")
        r = self.cmd("reelskills-skill-add", file_b64=base64.b64encode(buf.getvalue()).decode(), filename="w.zip")
        self.assertEqual(r["added"], "whiteboard-reels")
        self.assertTrue((module.SKILLS_DIR / "whiteboard-reels" / "references" / "look.md").exists())
        bad = io.BytesIO()
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("SKILL.md", self.SKILL.replace("Whiteboard Reels", "evil"))
            z.writestr("../../escape.txt", "x")
        r = self.cmd("reelskills-skill-add", file_b64=base64.b64encode(bad.getvalue()).decode(), filename="b.zip")
        self.assertIn("error", r)
        self.assertFalse((module.SKILLS_DIR.parent / "escape.txt").exists())

    def test_use_installed_and_remove(self):
        (module.SKILLS_DIR / "my-style").mkdir()
        (module.SKILLS_DIR / "my-style" / "SKILL.md").write_text("---\nname: my-style\ndescription: x\n---\nbody")
        r = self.cmd("reelskills-skill-use", name="my-style")
        self.assertIn("my-style", [k["name"] for k in r["skills"]])
        r = self.cmd("reelskills-skill-remove", name="my-style")
        self.assertNotIn("my-style", [k["name"] for k in r["skills"]])
        self.assertTrue((module.SKILLS_DIR / "my-style" / "SKILL.md").exists())  # installed skill files are left alone
        self.cmd("reelskills-skill-add", content=self.SKILL)
        r = self.cmd("reelskills-skill-remove", name="whiteboard-reels")
        self.assertFalse((module.SKILLS_DIR / "whiteboard-reels").exists())
        self.assertTrue(r["moved_to"] and Path(r["moved_to"], "SKILL.md").exists())  # kept aside, not deleted
        self.assertIn("error", self.cmd("reelskills-skill-remove", name="hyperframes"))


if __name__ == "__main__":
    unittest.main()
