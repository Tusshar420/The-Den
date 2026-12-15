"""Skill menu for the chat box.

One command (POST /modules/commands/skills-list) returns {"skills": [{"name", "description"}]}: every
skill found under ~/.claude/skills (also one level down, e.g. synced/<id>/<skill>/). Only the name and
description from each SKILL.md are read. The page adds "Use the <name> skill." to the message.

A module: after a change, POST /modules/skill_picker/reload - never a restart.
"""

import re
from pathlib import Path

SKILLS_DIR = Path.home() / ".claude" / "skills"
SKIP = ("skills-off", "skills-removed")

# Group shown in the chat Skill menu. Anything not listed lands in "Other".
GROUPS = {
    "Design": ["ui-ux-pro-max"],
    "Motion": ["motion"],
    "3D · Build a scene": ["threejs-fundamentals", "threejs-geometry", "threejs-materials", "threejs-textures", "threejs-lighting"],
    "3D · Movement and input": ["threejs-animation", "threejs-interaction"],
    "3D · Effects": ["threejs-shaders", "threejs-postprocessing"],
    "3D · Files and speed": ["threejs-loaders", "threejs-asset-pipeline", "threejs-performance"],
    "3D · React": ["threejs-react-three-fiber"],
    "Documents": ["pdf", "docx", "xlsx", "pptx", "docs"],
    "Research and browser": ["deep-research", "built-in-browser", "chrome-browser", "computer-use"],
    "Video": ["watch", "editorial-avatar-reels", "hyperframes", "remotion-video-creation", "manim-video"],
    "Google and daily": ["google-workspace", "morning"],
    "Skill tools": ["skill-creator", "import-memory"],
}
ORDER = list(GROUPS) + ["Other"]


def group_of(name: str) -> str:
    for g, names in GROUPS.items():
        if name in names:
            return g
    return "3D · Build a scene" if name.startswith("threejs-") else "Other"


def _front(path: Path) -> dict:
    try:
        head = path.read_text(encoding="utf-8", errors="replace")[:3000]
    except OSError:
        return {}
    m = re.match(r"---\s*\n(.*?)\n---", head, re.S)
    out = {}
    for line in (m.group(1) if m else "").splitlines():
        k, sep, v = line.partition(":")
        if sep and k.strip() in ("name", "description"):
            out[k.strip()] = v.strip().strip("\"'")
    return out


def list_skills(base: Path = SKILLS_DIR) -> list[dict]:
    found: dict[str, str] = {}
    if not base.is_dir():
        return []
    for f in sorted(list(base.glob("*/SKILL.md")) + list(base.glob("*/*/SKILL.md")) + list(base.glob("*/*/*/SKILL.md"))):
        if f.relative_to(base).parts[0] in SKIP:
            continue
        meta = _front(f)
        name = meta.get("name") or f.parent.name
        if re.fullmatch(r"[A-Za-z0-9_.-]+", name) and name not in found:
            found[name] = (meta.get("description") or "")[:160]
    rows = [{"name": n, "description": d, "group": group_of(n)} for n, d in sorted(found.items())]
    return sorted(rows, key=lambda r: (ORDER.index(r["group"]), r["name"]))


class Module:
    def initialize(self, ctx):
        self.ctx = ctx
        ctx.register_command("skills-list", self.run, "List the installed Claude skills for the chat Skill menu")

    def run(self, arg: str) -> dict:
        return {"skills": list_skills()}
