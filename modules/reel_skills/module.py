"""
Reel Skills: the "Skills" tab of Reel Studio.

* Lists the video-making Claude skills installed on this computer (~/.claude/skills), each with what it does,
  how it makes a reel, and the example reels made with it.
* Make a reel with a skill: a topic (or a theme for the AI to pick from) -> a finished MP4.
    - "builtin" skills (editorial-avatar-reels) are made right here by editorial.py: free, about 5 minutes.
    - "agent" skills (HyperFrames, Remotion, Manim, ...) are handed to Claude Code as a Den task in the
      "General" project, told to save final.mp4 in a set folder; this module watches for it.
* Automatic: per skill, daily or weekly at an hour, from a list of topics or a theme.

Files: editable sources in workspace/reels/skills/<skill>/<id>/, videos served from static/reels/skills/<skill>/.
Commands (each takes a JSON string, never raises; problems come back as {"error": "why"}):
reelskills-status, reelskills-make, reelskills-schedule, reelskills-delete, reelskills-cancel.

A module: after a change, POST /modules/reel_skills/reload - never a restart.
"""

from __future__ import annotations

import json
import re
import secrets as pysecrets
import shutil
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from . import editorial

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SKILLS_DIR = Path.home() / ".claude" / "skills"
STATIC = ROOT / "static" / "reels" / "skills"
STATIC_URL = "/static/reels/skills/"
WORK = ROOT / "workspace" / "reels" / "skills"
TICK_SECONDS = 30

# Skills that can turn a topic into a reel. Anything else video-related is listed under "other" with the reason.
CATALOG: dict[str, dict[str, Any]] = {
    "editorial-avatar-reels": {
        "label": "Editorial avatar reels", "engine": "builtin", "icon": "🎙️",
        "what": "An illustrated presenter (Ira) explains one idea with clean editorial cards: Hindi or English voice, music, sound effects and captions.",
        "how": "Made right here, free, in about 5 minutes. Uses the Soundbox voice if the app is open, else the Mac voice.",
        "good_for": "Tips, how-tos, one-idea explainers"},
    "hyperframes": {
        "label": "HyperFrames motion graphics", "engine": "agent", "icon": "🎞️",
        "what": "Motion-graphics videos built from web pages: kinetic text, charts, titles, captions and transitions.",
        "how": "Claude Code builds and renders it with the HyperFrames skill. 15 to 40 minutes, uses your Claude plan.",
        "good_for": "Launch teasers, stats, kinetic-type reels"},
    "remotion-video-creation": {
        "label": "Remotion videos", "engine": "agent", "icon": "⚛️",
        "what": "Videos made with code (React + Remotion): animated text, charts, captions and transitions.",
        "how": "Claude Code builds and renders it with the Remotion skill. 15 to 40 minutes, uses your Claude plan.",
        "good_for": "Product explainers, data stories"},
    "manim-video": {
        "label": "Manim explainers", "engine": "agent", "icon": "📐",
        "what": "Clean maths-style animations for technical ideas: graphs, diagrams and step-by-step builds.",
        "how": "Claude Code builds and renders it with the Manim skill. 15 to 40 minutes; needs Manim installed (it will try).",
        "good_for": "Technical concepts, diagrams, how systems work"},
    "expressive-reel-studio": {
        "label": "Expressive Reel Studio", "engine": "agent", "icon": "🎭",
        "what": "Expressive Full HD reels with a strong hook, natural speech, facial acting, one colour palette and matching sound.",
        "how": "Claude Code makes it with this skill. Pick a level: Low is quickest, Best takes the most care. 15 to 40 minutes, uses your Claude plan.",
        "good_for": "Character-led explainers, story reels",
        "levels": [
            {"id": "low", "label": "Low", "hint": "Quickest. Fewer shots and tries, reuses one look. Still Full HD."},
            {"id": "normal", "label": "Normal", "hint": "Balanced. More expressions, gestures and sound."},
            {"id": "best", "label": "Best", "hint": "Most care. More acting detail, checks and polish rounds. Takes longest."}],
        "default_level": "normal"},
}
WHY_NOT = {
    "fal-ai-media": "makes clips with a paid service (fal.ai)", "videodb": "a paid video database service",
    "taste-application": "generates footage on a paid service (fal.ai)", "taste-distillation": "studies reference videos, doesn't make reels",
    "taste": "creative-direction notes for music edits", "tasteforge-video": "works from your own media files",
    "video-editing": "edits footage you already filmed", "ui-demo": "records a demo of a web app",
    "reverse-any-video": "rebuilds a video you give it", "short-video-distribution": "posts finished videos",
    "watch": "watches and reads videos", "style-sampling": "needs paid image/video services for its styles",
    "hyperframes-cli": "a helper used by HyperFrames", "hyperframes-registry": "a helper used by HyperFrames",
    "media-use": "a helper used by HyperFrames",
}
VIDEO_WORDS = re.compile(r"\b(video|videos|reel|reels|shorts|mp4|manim|remotion|hyperframes)\b", re.I)
LANGS = ("Hindi", "English")


class SkillError(RuntimeError):
    pass


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _front(path: Path) -> dict[str, str]:
    try:
        head = path.read_text(encoding="utf-8", errors="replace")[:3000]
    except OSError:
        return {}
    m = re.match(r"---\s*\n(.*?)\n---", head, re.S)
    out: dict[str, str] = {}
    for line in (m.group(1) if m else "").splitlines():
        k, sep, v = line.partition(":")
        if sep and k.strip() in ("name", "description"):
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def installed_skills(base: Optional[Path] = None) -> dict[str, dict[str, str]]:
    base = base or SKILLS_DIR
    out: dict[str, dict[str, str]] = {}
    if not base.is_dir():
        return out
    for d in sorted(base.iterdir()):
        f = d / "SKILL.md"
        if f.is_file():
            fm = _front(f)
            out[fm.get("name") or d.name] = {"description": fm.get("description", ""), "path": str(d)}
    return out


def parse_json(text: str) -> dict[str, Any]:
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        return json.loads(t)
    except ValueError:
        m = re.search(r"\{.*\}", t, re.S)
        if m:
            return json.loads(m.group(0))
        raise SkillError("The AI's answer wasn't readable - try again")


def agent_prompt(skill: str, topic: str, theme: str, language: str, notes: str, folder: Path, avoid: list[str],
                 level: str = "") -> str:
    what = (f"about: {topic}" if topic else
            f"on a fresh, specific idea you pick within this theme: {theme}" + (f" (not one of: {'; '.join(avoid[:15])})" if avoid else ""))
    return (
        f"Use the `{skill}` skill to make one finished vertical reel (1080x1920, 9:16, 30 fps, about 30 seconds) {what}.\n"
        f"Language for any voice and on-screen text: {language}. Audience: Indian office colleagues and creators.\n"
        + (f"Mode: {level.capitalize()} (the skill's effort level - follow that mode's limits)\n" if level else "")
        + (f"Owner's notes: {notes}\n" if notes else "") +
        f"\nWork only inside this folder (create it if needed): {folder}\n"
        f"When finished, the folder must contain:\n"
        f"- final.mp4 (H.264 + AAC, with sound if the skill adds sound)\n- cover.png (one strong frame)\n"
        f"- about.json: {{\"title\": \"...\", \"caption\": \"short post text\", \"hashtags\": [\"...\"]}}\n\n"
        "Rules: this is an automatic job, so don't ask questions or wait for approval - make sensible choices and finish. "
        "Use only free tools already on this computer. Don't sign up, upload, publish, send usage notes or spend money. "
        "Don't invent statistics, prices, dates or claims. If something essential is missing, write the reason to "
        "problem.txt in the folder and stop.")



SKILL_SPEC = """Write a Claude skill: a SKILL.md file that teaches an AI coding agent (Claude Code) to make one specific style of
short vertical video reel, from a topic, using only free tools on a normal computer.

The style: {idea}

Format (plain Markdown, under 1500 words):
- Start with YAML front matter exactly like this:
  ---
  name: short-kebab-case-name
  description: One sentence: what kind of reel it makes and when to use it.
  ---
- Then these sections: Purpose; Look and feel (exact colours as hex codes, fonts, layout, safe margins for 1080x1920);
  Story (beats and timing for about 30 seconds: hook, one idea, example, takeaway); Voice, music and sound;
  Animation rules (what moves, when, and why); Captions; Tools (free and local, e.g. HTML or React rendered to video
  with Chromium/Remotion, FFmpeg, a local text-to-speech voice; no paid services); Quality checks before delivery;
  Deliverables (final.mp4 at 1080x1920 30 fps with sound, cover.png, about.json with title, caption, hashtags).
- Be concrete (numbers, not adjectives). No made-up facts or statistics in the reels."""

SUMMARY_RULES = """You read a Claude skill file and describe it for a non-technical owner choosing how to make video reels.
Return ONLY JSON: {"name": "kebab-case name (from the file's front matter if it has one)",
"label": "short friendly title, max 40 chars", "icon": "one emoji", "what": "what reels it makes, max 160 chars, plain words",
"good_for": "max 60 chars", "description": "one sentence for the skill's front matter",
"makes_video": true or false, "note": "if it can't make a reel from a topic on its own, why, max 140 chars; else empty"}"""


def clean_name(x: Any) -> str:
    n = re.sub(r"[^a-z0-9]+", "-", str(x or "").lower()).strip("-")
    return n[:60].strip("-")


def with_front_matter(content: str, name: str, description: str) -> str:
    """The skill text with valid front matter: kept if it has one (name forced to `name`), added if not."""
    body = content.strip()
    m = re.match(r"---\s*\n(.*?)\n---\s*\n?", body, re.S)
    if m:
        lines = [l for l in m.group(1).splitlines() if not re.match(r"\s*name\s*:", l)]
        if not any(re.match(r"\s*description\s*:", l) for l in lines):
            lines.append(f"description: {description}")
        return "---\nname: " + name + "\n" + "\n".join(lines) + "\n---\n\n" + body[m.end():].lstrip()
    return f"---\nname: {name}\ndescription: {description}\n---\n\n{body}\n"


def unpack_zip(data: bytes, dest: Path, limit: int = 40 * 1024 * 1024) -> str:
    """Unpack a zipped skill (SKILL.md at the top or inside one folder) into dest. Returns SKILL.md's text.
    Refuses paths that escape the folder, links, too many files and too much data."""
    import io
    import zipfile
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise SkillError("That file isn't a readable zip")
    names = [i for i in z.infolist() if not i.is_dir() and "__MACOSX" not in i.filename and not i.filename.endswith(".DS_Store")]
    skill = sorted((i for i in names if i.filename.rsplit("/", 1)[-1] == "SKILL.md"), key=lambda i: i.filename.count("/"))
    if not skill:
        raise SkillError("The zip has no SKILL.md inside")
    root = skill[0].filename[: -len("SKILL.md")]
    picked = [i for i in names if i.filename.startswith(root)]
    if len(picked) > 400 or sum(i.file_size for i in picked) > limit:
        raise SkillError("That skill is too big (over 400 files or 40 MB)")
    dest.mkdir(parents=True, exist_ok=True)
    base = dest.resolve()
    for i in picked:
        rel = i.filename[len(root):]
        if (i.external_attr >> 16) & 0o170000 == 0o120000:
            continue  # symlink
        target = (dest / rel).resolve()
        if base not in target.parents:
            raise SkillError("The zip has a file that points outside its folder - not added")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(z.read(i))
    return (dest / "SKILL.md").read_text(encoding="utf-8", errors="replace")


class Module:
    def initialize(self, ctx):
        self.ctx = ctx
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._cancel = threading.Event()
        self._busy = ""      # id being made by the built-in engine
        self._install_skill()
        self._seed_examples()
        for name, fn, desc in (
            ("reelskills-status", self.status, "Reel Skills: video skills, their examples, reels being made and schedules"),
            ("reelskills-make", self.make, "Reel Skills: make a reel with a skill from a topic"),
            ("reelskills-schedule", self.schedule, "Reel Skills: switch automatic reels on or off for a skill"),
            ("reelskills-delete", self.delete, "Reel Skills: delete a made reel"),
            ("reelskills-cancel", self.cancel, "Reel Skills: stop the reel being made"),
            ("reelskills-skill-draft", self.skill_draft, "Reel Skills: let the AI write a new reel skill from a description"),
            ("reelskills-skill-add", self.skill_add, "Reel Skills: add a reel skill from pasted text, a file or a zip"),
            ("reelskills-skill-use", self.skill_use, "Reel Skills: use an installed skill for reels"),
            ("reelskills-skill-remove", self.skill_remove, "Reel Skills: take a skill off the reel list"),
        ):
            ctx.register_command(name, self._command(fn), desc)

    def start(self):
        self._thread = threading.Thread(target=self._loop, daemon=True, name="den-reel-skills")
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._cancel.set()
        self._thread.join(timeout=15)

    # ----------------------------------------------------------------- setup

    def _install_skill(self) -> None:
        """Put the bundled skills (editorial-avatar-reels, expressive-reel-studio) where Claude Code finds them
        (only those that aren't there yet)."""
        for name in ("editorial-avatar-reels", "expressive-reel-studio"):
            src, dst = HERE / "skills" / name, SKILLS_DIR / name
            try:
                if src.is_dir() and not (dst / "SKILL.md").exists():
                    shutil.copytree(src, dst, dirs_exist_ok=True,
                                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
            except OSError:
                self.ctx.log.exception("Couldn't install the %s skill", name)

    def _seed_examples(self) -> None:
        made = self._made()
        if any(m.get("id") == "example-4-dibbe" for m in made):
            return
        d = "editorial-avatar-reels"
        if not (STATIC / d / "example-4-dibbe.mp4").exists():
            return
        made.append({"id": "example-4-dibbe", "skill": d, "kind": "example", "status": "ready",
                     "title": "4 डिब्बे: 30 सेकंड में कोई भी बात कैसे समझाएँ",
                     "topic": "Kisi bhi baat ko 30 second mein samjhane ka formula", "language": "Hindi",
                     "caption": "आपकी रील 3 सेकंड में स्किप हो जाती है? शायद दिक्कत कहानी में है।\n30 सेकंड में कोई भी बात समझाने का आसान फ़ॉर्मूला — चार डिब्बे: हुक, एक बात, उदाहरण, सीख।",
                     "hashtags": ["ReelTips", "Explainer", "HindiReels"], "video": f"{d}/example-4-dibbe.mp4",
                     "poster": f"{d}/example-4-dibbe.png", "seconds": 36.2, "created": "2026-12-13T21:20:00",
                     "voice": "Soundbox Kokoro (hf_alpha)", "dir": str(ROOT / "workspace" / "reels" / "editorial-avatar-demo"),
                     "engine": "builtin", "note": "The first example, made by hand with the skill (every step of the skill shown)."})
        self.ctx.set_state("made", made)

    # ----------------------------------------------------------------- plumbing

    def _command(self, fn):
        def run(arg: str):
            try:
                data = json.loads(arg or "{}")
                if not isinstance(data, dict):
                    data = {}
            except ValueError:
                data = {}
            try:
                return fn(data)
            except (SkillError, editorial.EngineError) as e:
                return {"error": str(e)}
            except Exception as e:
                self.ctx.log.exception("Reel Skills command failed")
                return {"error": f"Something went wrong: {e}"}
        return run

    def _made(self) -> list[dict[str, Any]]:
        return list(self.ctx.get_state("made") or [])

    def _schedules(self) -> dict[str, dict[str, Any]]:
        return dict(self.ctx.get_state("schedules") or {})

    def _update(self, item_id: str, **changes: Any) -> Optional[dict[str, Any]]:
        with self._lock:
            made = self._made()
            for m in made:
                if m["id"] == item_id:
                    m.update(changes)
                    self.ctx.set_state("made", made)
                    return m
        return None

    def _add(self, item: dict[str, Any]) -> None:
        with self._lock:
            made = [item] + self._made()
            keep = max(10, int(self.ctx.config.get("max_kept", 80)))
            made_keep, extra = made[:keep], made[keep:]
            for old in extra:
                if old.get("kind") == "example":
                    made_keep.append(old)
                else:
                    self._remove_files(old)
            self.ctx.set_state("made", made_keep)

    def _remove_files(self, m: dict[str, Any]) -> None:
        for k in ("video", "poster", "srt"):
            if m.get(k) and m.get("kind") != "example":
                (STATIC / m[k]).unlink(missing_ok=True)

    def _model(self) -> dict[str, Any]:
        import providers
        import router
        picked = router.get_model(self.ctx.config.get("model") or None)
        if picked and picked.get("provider") in providers.COMPLETERS and router.availability(picked)[0]:
            return picked
        fallback = router.cheapest_api_model()
        if not fallback:
            raise SkillError("No AI model is available right now - try again in a bit")
        return fallback

    def ask(self, system: str, prompt: str) -> dict[str, Any]:
        import db
        import providers
        model = self._model()
        try:
            out = providers.complete(model, [{"role": "user", "content": prompt}], system, 300)
        except providers.ProviderError as e:
            raise SkillError(f"The AI couldn't answer: {e}")
        db.log_usage("reel_skills", model["id"], out.input_tokens, out.output_tokens,
                     providers.estimate_cost(model, out.input_tokens, out.output_tokens))
        return parse_json(out.text)

    # ----------------------------------------------------------------- views

    def _skill_list(self) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
        inst = installed_skills()
        made = self._made()
        scheds = self._schedules()
        usable, other = [], []
        for name, meta in self._catalog().items():
            if name not in inst:
                continue
            items = [self._view(m) for m in made if m.get("skill") == name]
            s = {**self._default_schedule(name), **scheds.get(name, {})}
            usable.append({"name": name, **meta, "description": inst[name]["description"], "path": inst[name]["path"],
                           "examples": [i for i in items if i["kind"] == "example"],
                           "made": [i for i in items if i["kind"] != "example"],
                           "schedule": {**s, "next": self._next_run(s)}})
        cat = self._catalog()
        for name, info in inst.items():
            if name in cat:
                continue
            if name in WHY_NOT or VIDEO_WORDS.search(name + " " + info["description"][:200]):
                other.append({"name": name, "description": info["description"][:220],
                              "why": WHY_NOT.get(name, "not set up for automatic reels yet"), "can_use": name not in WHY_NOT})
        all_installed = [{"name": n, "description": i["description"][:160]} for n, i in inst.items() if n not in cat]
        self._all_installed = all_installed
        return usable, other

    def _view(self, m: dict[str, Any]) -> dict[str, Any]:
        url = lambda k: STATIC_URL + m[k] if m.get(k) else ""
        return {**m, "kind": m.get("kind", "made"), "video_url": url("video"), "poster_url": url("poster"), "srt_url": url("srt")}

    def _default_schedule(self, name: str) -> dict[str, Any]:
        return {"on": False, "every": "daily", "hour": 9, "theme": "", "topics": [], "language": "Hindi", "notes": "", "last": ""}

    def _next_run(self, s: dict[str, Any]) -> str:
        """When the next automatic reel is due: `hour` o'clock, a day (or week) after the last one; the first one on
        the first `hour` o'clock after it was switched on."""
        if not s.get("on"):
            return ""
        hour = int(s.get("hour", 9))
        try:
            if s.get("last"):
                base = datetime.fromisoformat(s["last"])
                at = (base + timedelta(days=7 if s.get("every") == "weekly" else 1)).replace(hour=hour, minute=0, second=0, microsecond=0)
            else:
                base = datetime.fromisoformat(s.get("since") or _now())
                at = base.replace(hour=hour, minute=0, second=0, microsecond=0)
                if at <= base:
                    at += timedelta(days=1)
        except ValueError:
            return ""
        return at.isoformat(timespec="minutes")

    def _level(self, skill: str, value: Any) -> str:
        """The skill's level to use: the one asked for if the skill has it, else its default. '' if it has no levels."""
        meta = self._catalog().get(skill) or {}
        ids = [l["id"] for l in meta.get("levels") or []]
        if not ids:
            return ""
        v = str(value or "").strip().lower()
        return v if v in ids else (meta.get("default_level") or ids[0])

    def status(self, data: dict[str, Any]) -> dict[str, Any]:
        usable, other = self._skill_list()
        ready = editorial.readiness(self.ctx.config.get("soundbox_url") or "http://127.0.0.1:17494")
        try:
            self._model()
            ready["ai"] = True
        except Exception:
            ready["ai"] = False
        return {"v": 3, "skills": usable, "other": other, "installed": getattr(self, "_all_installed", []), "ready": ready,
                "busy": self._busy, "langs": list(LANGS), "skill_prompt": SKILL_SPEC.replace("{idea}", "<describe the reel style you want here>")}

    # ----------------------------------------------------------------- make

    def make(self, data: dict[str, Any]) -> dict[str, Any]:
        skill = str(data.get("skill") or "")
        if skill not in self._catalog() or skill not in installed_skills():
            raise SkillError("That skill isn't installed on this computer")
        topic = str(data.get("topic") or "").strip()[:500]
        theme = str(data.get("theme") or "").strip()[:500]
        if not topic and not theme:
            raise SkillError("Write what the reel is about first")
        lang = data.get("language") if data.get("language") in LANGS else "Hindi"
        self._queue(skill, topic, theme, lang, str(data.get("notes") or "").strip()[:800], auto=False,
                    level=self._level(skill, data.get("level")))
        return self.status({})

    def _queue(self, skill: str, topic: str, theme: str, lang: str, notes: str, auto: bool, level: str = "") -> dict[str, Any]:
        engine = self._catalog()[skill]["engine"]
        if engine == "agent" and any(m.get("skill") == skill and m.get("status") in ("queued", "making") for m in self._made()):
            raise SkillError("A reel with this skill is already being made - wait for it to finish")
        rid = pysecrets.token_hex(5)
        item = {"id": rid, "skill": skill, "kind": "made", "engine": engine, "status": "queued", "auto": auto,
                "title": topic or ("New idea: " + theme), "topic": topic, "theme": theme, "language": lang, "notes": notes, "level": level,
                "created": _now(), "message": "Waiting to start…", "progress": 0.0, "video": "", "poster": "", "srt": "",
                "seconds": 0, "error": "", "caption": "", "hashtags": [], "dir": str(WORK / skill / rid)}
        self._add(item)
        if engine == "agent":
            self._start_agent(item)
        return item

    def _avoid(self, skill: str) -> list[str]:
        return [m["title"] for m in self._made() if m.get("skill") == skill and m.get("status") == "ready"][:20]

    def _start_agent(self, item: dict[str, Any]) -> None:
        import db
        name = self.ctx.config.get("agent_project") or "General"
        proj = db.get_project_by_name(name)
        if not proj:
            self._update(item["id"], status="failed", error=f"The Den project “{name}” is missing, so Claude Code has nowhere to work")
            raise SkillError(f"The Den project “{name}” is missing")
        folder = Path(item["dir"])
        folder.mkdir(parents=True, exist_ok=True)
        prompt = agent_prompt(item["skill"], item["topic"], item["theme"], item["language"], item["notes"], folder, self._avoid(item["skill"]),
                              item.get("level", ""))
        task = db.add_task(proj["id"], prompt, title=f"Reel ({self._catalog()[item['skill']]['label']}): {(item['topic'] or item['theme'])[:60]}",
                           source="reel_skills")
        self._update(item["id"], status="making", task_id=task.get("id"), message="Claude Code is making it…", progress=0.1)

    def _run_builtin(self, item: dict[str, Any]) -> None:
        rid = item["id"]
        self._busy = rid
        self._cancel.clear()
        try:
            self._update(rid, status="making", message="Writing the script…", progress=0.05, started=_now())
            topic = item["topic"] or f"A fresh, specific, useful idea within this theme: {item['theme']}"
            system, prompt = editorial.plan_prompt(topic, item["language"], item.get("notes", ""), self._avoid(item["skill"]))
            plan = editorial.clean_plan(self.ask(system, prompt))
            self._update(rid, title=plan["title"], caption=plan["caption"], hashtags=plan["hashtags"],
                         lines=[l for sc in plan["scenes"] for l in sc["lines"]], progress=0.12)
            res = editorial.make(Path(item["dir"]), plan, item["language"], self.ctx.config.get("soundbox_url") or "http://127.0.0.1:17494",
                                 progress=lambda msg, p: self._update(rid, message=msg, progress=round(p, 3)),
                                 cancelled=self._cancel.is_set)
            self._publish(rid, item["skill"], res["video"], res["cover"], res["srt"])
            self._update(rid, status="ready", message="", progress=1.0, seconds=res["seconds"], voice=res["voice"], finished=_now())
        except Exception as e:
            if not isinstance(e, (SkillError, editorial.EngineError)):
                self.ctx.log.exception("Reel Skills: making a reel failed")
            self._update(rid, status="failed", error=str(e) or "Unknown problem", message="")
        finally:
            self._busy = ""

    def _publish(self, rid: str, skill: str, video: Path, cover: Optional[Path], srt: Optional[Path]) -> None:
        out = STATIC / skill
        out.mkdir(parents=True, exist_ok=True)
        shutil.copy(video, out / f"{rid}.mp4")
        changes: dict[str, Any] = {"video": f"{skill}/{rid}.mp4"}
        if cover and cover.exists():
            shutil.copy(cover, out / f"{rid}.png")
            changes["poster"] = f"{skill}/{rid}.png"
        else:
            ff = editorial.find_ffmpeg()
            if ff:
                import subprocess
                subprocess.run([ff, "-v", "error", "-y", "-ss", "3", "-i", str(video), "-frames:v", "1", str(out / f"{rid}.png")], timeout=120)
                if (out / f"{rid}.png").exists():
                    changes["poster"] = f"{skill}/{rid}.png"
        if srt and srt.exists():
            shutil.copy(srt, out / f"{rid}.srt")
            changes["srt"] = f"{skill}/{rid}.srt"
        self._update(rid, **changes)

    def _agent_progress(self, m: dict[str, Any], st: str) -> None:
        """Keep the 'in progress' line honest while Claude Code works: waiting vs working, and a rough bar by time."""
        tid = m.get("task_id")
        if st == "queued":
            upd = {"message": f"Waiting its turn in the Den's task list (task #{tid})…", "progress": 0.05}
        else:
            started = m.get("started") or _now()
            try:
                mins = (datetime.now() - datetime.fromisoformat(started)).total_seconds() / 60
            except (TypeError, ValueError):
                mins = 0.0
            upd = {"message": f"Claude Code is working on it (task #{tid})…", "progress": round(min(0.9, 0.1 + mins / 40 * 0.8), 3)}
            if not m.get("started"):
                upd["started"] = started
        if any(m.get(k) != v for k, v in upd.items()):
            self._update(m["id"], **upd)

    def _check_agents(self) -> None:
        import db
        for m in self._made():
            if m.get("engine") != "agent" or m.get("status") != "making" or not m.get("task_id"):
                continue
            folder = Path(m["dir"])
            task = db.get_task(int(m["task_id"])) or {}
            st = task.get("status", "deleted")
            if st not in ("done", "error", "cancelled", "deleted"):
                self._agent_progress(m, st)
                continue
            if st in ("done", "error", "cancelled", "deleted"):
                final = folder / "final.mp4"
                if final.exists() and final.stat().st_size > 10000:
                    about = {}
                    try:
                        about = json.loads((folder / "about.json").read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        pass
                    self._publish(m["id"], m["skill"], final, folder / "cover.png", None)
                    ff = editorial.find_ffmpeg()
                    secs = 0.0
                    if ff:
                        import subprocess
                        probe = str(Path(ff).with_name("ffprobe"))
                        try:
                            secs = round(float(subprocess.run([probe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(final)],
                                                              capture_output=True, text=True, timeout=60).stdout or 0), 1)
                        except (ValueError, OSError):
                            pass
                    self._update(m["id"], status="ready", progress=1.0, message="", seconds=secs, finished=_now(),
                                 title=str(about.get("title") or m["title"])[:120], caption=str(about.get("caption") or "")[:1500],
                                 hashtags=[str(h).lstrip("#") for h in (about.get("hashtags") or [])][:10])
                else:
                    why = ""
                    try:
                        why = (folder / "problem.txt").read_text(encoding="utf-8")[:400]
                    except OSError:
                        pass
                    self._update(m["id"], status="failed", message="",
                                 error=why or {"cancelled": "The Claude Code task was stopped", "deleted": "The Claude Code task was deleted"}.get(st, "Claude Code finished without saving final.mp4"))

    # ----------------------------------------------------------------- automatic

    def schedule(self, data: dict[str, Any]) -> dict[str, Any]:
        skill = str(data.get("skill") or "")
        if skill not in self._catalog():
            raise SkillError("Unknown skill")
        with self._lock:
            scheds = self._schedules()
            s = {**self._default_schedule(skill), **scheds.get(skill, {})}
            if "on" in data:
                if bool(data["on"]) and not s.get("on"):
                    s["since"], s["last"] = _now(), ""
                s["on"] = bool(data["on"])
            if data.get("every") in ("daily", "weekly"):
                s["every"] = data["every"]
            if "hour" in data:
                try:
                    s["hour"] = max(0, min(23, int(data["hour"])))
                except (TypeError, ValueError):
                    raise SkillError("Pick an hour from 0 to 23")
            for k, n in (("theme", 500), ("notes", 800)):
                if k in data:
                    s[k] = str(data[k] or "").strip()[:n]
            if "topics" in data:
                raw = data["topics"] if isinstance(data["topics"], list) else str(data["topics"] or "").splitlines()
                s["topics"] = [str(t).strip()[:300] for t in raw if str(t).strip()][:60]
            if data.get("language") in LANGS:
                s["language"] = data["language"]
            if "level" in data:
                s["level"] = self._level(skill, data["level"])
            if s["on"] and not s["theme"] and not s["topics"]:
                raise SkillError("Add a theme or a few topics, so the automatic reels know what to be about")
            scheds[skill] = s
            self.ctx.set_state("schedules", scheds)
        return self.status({})

    def _due(self) -> None:
        now = datetime.now()
        for skill, s in self._schedules().items():
            if not s.get("on") or skill not in self._catalog():
                continue
            nxt = self._next_run(s)
            if not nxt or datetime.fromisoformat(nxt) > now:
                continue
            with self._lock:
                scheds = self._schedules()
                cur = scheds.get(skill, s)
                topics = list(cur.get("topics") or [])
                topic = topics.pop(0) if topics else ""
                cur.update(last=now.isoformat(timespec="seconds"), topics=topics)
                scheds[skill] = cur
                self.ctx.set_state("schedules", scheds)
            try:
                self._queue(skill, topic, cur.get("theme", ""), cur.get("language", "Hindi"), cur.get("notes", ""), auto=True,
                            level=self._level(skill, cur.get("level")))
            except SkillError as e:
                self.ctx.log.warning("Automatic reel for %s skipped: %s", skill, e)

    def _loop(self) -> None:
        # anything left "making" by the built-in engine when the Den stopped is marked so it doesn't look stuck
        for m in self._made():
            if m.get("engine") == "builtin" and m.get("status") == "making":
                self._update(m["id"], status="failed", error="Stopped before it was finished", message="")
        while not self._stop.is_set():
            try:
                self._due()
                self._check_agents()
                if not self._busy:
                    nxt = next((m for m in reversed(self._made()) if m.get("engine") == "builtin" and m.get("status") == "queued"), None)
                    if nxt:
                        self._run_builtin(nxt)
                        continue
            except Exception:
                self.ctx.log.exception("Reel Skills loop failed")
            self._stop.wait(TICK_SECONDS)

    # ----------------------------------------------------------------- adding skills

    def _custom(self) -> dict[str, dict[str, Any]]:
        return dict(self.ctx.get_state("custom") or {})

    def _catalog(self) -> dict[str, dict[str, Any]]:
        return {**CATALOG, **self._custom()}

    def ask_text(self, system: str, prompt: str) -> str:
        import db
        import providers
        model = self._model()
        try:
            out = providers.complete(model, [{"role": "user", "content": prompt}], system, 300)
        except providers.ProviderError as e:
            raise SkillError(f"The AI couldn't answer: {e}")
        db.log_usage("reel_skills", model["id"], out.input_tokens, out.output_tokens,
                     providers.estimate_cost(model, out.input_tokens, out.output_tokens))
        return out.text

    def _summary(self, content: str) -> dict[str, Any]:
        """What the skill is, in plain words. Falls back to its own front matter if the AI isn't available."""
        fm = {}
        m = re.match(r"---\s*\n(.*?)\n---", content.strip(), re.S)
        for line in (m.group(1) if m else "").splitlines():
            k, sep, v = line.partition(":")
            if sep:
                fm[k.strip()] = v.strip().strip('"').strip("'")
        try:
            out = self.ask(SUMMARY_RULES, content[:9000])
        except Exception:
            out = {}
        desc = str(out.get("description") or fm.get("description") or "").strip()[:300]
        return {"name": clean_name(fm.get("name") or out.get("name")), "label": str(out.get("label") or "").strip()[:40],
                "icon": str(out.get("icon") or "🧩").strip()[:4], "what": str(out.get("what") or desc).strip()[:200],
                "good_for": str(out.get("good_for") or "").strip()[:70], "description": desc or "Makes short vertical video reels.",
                "makes_video": out.get("makes_video") is not False, "note": str(out.get("note") or "").strip()[:160]}

    def _register(self, name: str, info: dict[str, Any], source: str) -> None:
        with self._lock:
            custom = self._custom()
            custom[name] = {"label": info.get("label") or name.replace("-", " ").capitalize(), "engine": "agent",
                            "icon": info.get("icon") or "🧩", "what": info.get("what") or info.get("description", ""),
                            "how": "Claude Code makes it with this skill. 15 to 40 minutes, uses your Claude plan.",
                            "good_for": info.get("good_for") or "Your own reel style", "custom": True, "source": source,
                            "warning": "" if info.get("makes_video", True) else (info.get("note") or "This skill may not make videos on its own."),
                            "added": _now()}
            self.ctx.set_state("custom", custom)

    def skill_draft(self, data: dict[str, Any]) -> dict[str, Any]:
        idea = str(data.get("idea") or "").strip()[:2000]
        if len(idea) < 10:
            raise SkillError("Describe the reel style in a sentence or two first")
        text = self.ask_text("You write precise, practical Claude skill files. Return only the Markdown file, nothing else.",
                             SKILL_SPEC.replace("{idea}", idea))
        text = re.sub(r"^```(?:markdown|md)?\s*|\s*```$", "", text.strip())
        if "---" not in text[:10]:
            raise SkillError("The AI didn't write a usable skill - try again")
        return {"content": text}

    def skill_add(self, data: dict[str, Any]) -> dict[str, Any]:
        """From pasted text (`content`) or a file (`file_b64` + `filename`: a .md or a .zip skill folder)."""
        import base64
        import tempfile
        content = str(data.get("content") or "")
        zip_bytes = b""
        if data.get("file_b64"):
            try:
                raw = base64.b64decode(str(data["file_b64"]).split(",")[-1], validate=False)
            except ValueError:
                raise SkillError("That file couldn't be read")
            if len(raw) > 20 * 1024 * 1024:
                raise SkillError("That file is over 20 MB")
            if str(data.get("filename") or "").lower().endswith(".zip") or raw[:2] == b"PK":
                zip_bytes = raw
            else:
                content = raw.decode("utf-8", errors="replace")
        tmp = None
        if zip_bytes:
            tmp = Path(tempfile.mkdtemp(prefix="reel-skill-"))
            content = unpack_zip(zip_bytes, tmp)
        if len(content.strip()) < 40:
            raise SkillError("Paste the skill's text (its SKILL.md), upload the file, or let the AI write one")
        if len(content) > 300_000:
            raise SkillError("That text is too long for one skill")
        info = self._summary(content)
        name = clean_name(data.get("name")) or info["name"] or clean_name(info["label"])
        if not name:
            raise SkillError("Give the skill a short name")
        inst = installed_skills()
        custom = self._custom()
        dest = SKILLS_DIR / name
        if name in CATALOG or (name in inst and name not in custom) or (dest.exists() and name not in custom):
            if tmp:
                shutil.rmtree(tmp, ignore_errors=True)
            raise SkillError(f"A skill called “{name}” is already on this computer. Give this one a different name.")
        if dest.exists():  # replacing one added here before: keep the old copy aside, never delete it
            self._set_aside(dest)
        if tmp:
            shutil.move(str(tmp), str(dest))
        else:
            dest.mkdir(parents=True, exist_ok=True)
        (dest / "SKILL.md").write_text(with_front_matter(content, name, info["description"]), encoding="utf-8")
        self._register(name, info, "zip" if zip_bytes else str(data.get("source") or "paste"))
        out = self.status({})
        out["added"] = name
        out["note"] = self._custom()[name]["warning"]
        return out

    def skill_use(self, data: dict[str, Any]) -> dict[str, Any]:
        name = str(data.get("name") or "")
        inst = installed_skills()
        if name not in inst:
            raise SkillError("That skill isn't on this computer")
        if name in self._catalog():
            raise SkillError("That skill is already on the list")
        try:
            content = (Path(inst[name]["path"]) / "SKILL.md").read_text(encoding="utf-8", errors="replace")
        except OSError:
            content = inst[name]["description"]
        self._register(name, self._summary(content), "installed")
        out = self.status({})
        out["added"] = name
        out["note"] = self._custom()[name]["warning"]
        return out

    def _set_aside(self, folder: Path) -> Path:
        """Move a skill folder to ~/.claude/skills-removed/ (kept, can be moved back by hand)."""
        bin_ = SKILLS_DIR.parent / "skills-removed"
        bin_.mkdir(parents=True, exist_ok=True)
        target = bin_ / f"{folder.name}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        shutil.move(str(folder), str(target))
        return target

    def skill_remove(self, data: dict[str, Any]) -> dict[str, Any]:
        name = str(data.get("name") or "")
        custom = self._custom()
        if name not in custom:
            raise SkillError("Only skills you added can be taken off the list")
        if any(m.get("skill") == name and m.get("status") in ("queued", "making") for m in self._made()):
            raise SkillError("A reel is being made with it - wait for it to finish")
        info = custom.pop(name)
        with self._lock:
            self.ctx.set_state("custom", custom)
            sc = self._schedules()
            if name in sc:
                sc[name]["on"] = False
                self.ctx.set_state("schedules", sc)
        moved = ""
        if info.get("source") != "installed" and (SKILLS_DIR / name).exists():
            moved = str(self._set_aside(SKILLS_DIR / name))
        out = self.status({})
        out["removed"] = name
        out["moved_to"] = moved
        return out

    # ----------------------------------------------------------------- other

    def delete(self, data: dict[str, Any]) -> dict[str, Any]:
        rid = str(data.get("id") or "")
        with self._lock:
            made = self._made()
            m = next((x for x in made if x["id"] == rid), None)
            if not m:
                raise SkillError("That reel isn't there any more")
            if m.get("kind") == "example":
                raise SkillError("Examples stay, so you can always see what a skill does")
            if m.get("status") == "making" and m.get("engine") == "builtin":
                raise SkillError("It's being made right now - press Stop first")
            self._remove_files(m)
            self.ctx.set_state("made", [x for x in made if x["id"] != rid])
        return self.status({})

    def cancel(self, data: dict[str, Any]) -> dict[str, Any]:
        rid = str(data.get("id") or "")
        m = next((x for x in self._made() if x["id"] == rid), None)
        if m and m.get("engine") == "agent" and m.get("task_id"):
            raise SkillError("This one is a Claude Code task - stop it from the Den's task list")
        if m and m.get("status") == "queued":
            self._update(rid, status="failed", error="Stopped", message="")
        elif self._busy:
            self._cancel.set()
        return self.status({})
