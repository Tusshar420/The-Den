"""Agents page backend.

Commands (POST /modules/commands/<name>, body {"arg": "<json>"}):
  agents-list   every agent in ~/.claude/agents (and the switched-off ones in ~/.claude/agents-off)
  agents-set    {"name", "on": bool}   switch an agent off or on (the file moves between the two folders)
  agents-fav    {"name"}               star / un-star
  agents-read   {"name"}               the agent's full instructions (read only)
  agents-tried  {"name"}               remember the agent was tried (a counter only, never the prompt)

Only names, descriptions and the agent files themselves are read. Nothing is sent anywhere.

The Den pro team (den_team/*.md) is copied into ~/.claude/agents when the module starts, so
Octopus's orchestrator (agents.json "octopus_orchestrator") can hand work to them on any computer.
A file already there - or switched off in agents-off - is left alone, so your edits and switches stay.
A module: after a change, POST /modules/agents_hub/reload - never a restart.
"""

import json
import re
from pathlib import Path

from .catalog import CATALOG, GROUPS, RECOMMENDED

BASE = Path.home() / ".claude"
ON_DIR = BASE / "agents"
OFF_DIR = BASE / "agents-off"
NAME_RE = re.compile(r"[A-Za-z0-9_.-]+")
TEAM_DIR = Path(__file__).resolve().parent / "den_team"


def install_team(src: Path = TEAM_DIR, on_dir: Path = ON_DIR, off_dir: Path = OFF_DIR) -> list[str]:
    """Copy the pro team's agent files in, never over an existing (or switched-off) one."""
    added = []
    for f in sorted(src.glob("*.md")) if src.is_dir() else []:
        if (on_dir / f.name).exists() or (off_dir / f.name).exists():
            continue
        on_dir.mkdir(parents=True, exist_ok=True)
        (on_dir / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
        added.append(f.stem)
    return added


def _front(path: Path) -> tuple[dict, str]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}, ""
    m = re.match(r"---\s*\n(.*?)\n---\s*\n?(.*)", text, re.S)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        k, sep, v = line.partition(":")
        if sep and k.strip() in ("name", "description", "tools", "model"):
            meta[k.strip()] = v.strip().strip("\"'")
    return meta, m.group(2)


def _clean(desc: str) -> str:
    d = re.sub(r"\b(MUST BE USED|Use PROACTIVELY|Use immediately)[^.]*\.?", "", desc).strip()
    return (d[:200] + "…") if len(d) > 200 else d


def _scan(folder: Path, on: bool) -> list[dict]:
    rows = []
    if not folder.is_dir():
        return rows
    for f in sorted(folder.glob("*.md")):
        meta, _ = _front(f)
        name = meta.get("name") or f.stem
        if not NAME_RE.fullmatch(name) or f.stem != name and not NAME_RE.fullmatch(f.stem):
            continue
        cat = CATALOG.get(name)
        group, use, sample = cat if cat else ("Other", _clean(meta.get("description", "")) or "No description.", "Tell me, in two sentences, what you can help me with.")
        tools = [t.strip() for t in meta.get("tools", "").split(",") if t.strip()]
        rows.append({
            "name": name, "file": f.stem, "group": group, "use": use, "sample": sample,
            "tools": tools, "model": meta.get("model", ""), "on": on,
            "can_edit_files": any(t in ("Write", "Edit") for t in tools),
            "recommended": group in RECOMMENDED,
        })
    return rows


def _args(arg) -> dict:
    if isinstance(arg, dict):
        return arg
    try:
        v = json.loads(arg or "{}")
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


class Module:
    def initialize(self, ctx):
        self.ctx = ctx
        try:
            added = install_team()
            if added:
                ctx.log.info("installed the Den pro team agents: %s", ", ".join(added))
        except OSError as e:
            ctx.log.warning("could not install the Den pro team agents: %s", e)
        ctx.register_command("agents-list", self.list, "List the Claude agents with plain-language use cases")
        ctx.register_command("agents-set", self.set_on, "Switch an agent off or on")
        ctx.register_command("agents-fav", self.fav, "Star or un-star an agent")
        ctx.register_command("agents-read", self.read, "Show an agent's full instructions")
        ctx.register_command("agents-tried", self.tried, "Count a try of an agent")

    # -- helpers
    def _find(self, name: str):
        if not NAME_RE.fullmatch(name or ""):
            return None, None
        for folder, on in ((ON_DIR, True), (OFF_DIR, False)):
            for f in folder.glob("*.md") if folder.is_dir() else []:
                meta, _ = _front(f)
                if (meta.get("name") or f.stem) == name:
                    return f, on
        return None, None

    # -- commands
    def list(self, arg=""):
        favs = set(self.ctx.get_state("favs", []))
        tries = self.ctx.get_state("tries", {})
        rows = _scan(ON_DIR, True) + _scan(OFF_DIR, False)
        for r in rows:
            r["fav"] = r["name"] in favs
            r["tries"] = int(tries.get(r["name"], 0))
        rows.sort(key=lambda r: (GROUPS.index(r["group"]), r["name"]))
        return {"agents": rows, "groups": GROUPS}

    def set_on(self, arg):
        a = _args(arg)
        f, now_on = self._find(a.get("name", ""))
        if not f:
            return {"error": "That agent was not found."}
        want = bool(a.get("on"))
        if want != now_on:
            dest = (ON_DIR if want else OFF_DIR)
            dest.mkdir(parents=True, exist_ok=True)
            target = dest / f.name
            if target.exists():
                return {"error": "An agent with that file name is already there."}
            f.rename(target)
        return self.list()

    def fav(self, arg):
        name = _args(arg).get("name", "")
        favs = list(self.ctx.get_state("favs", []))
        if name in favs:
            favs.remove(name)
        elif NAME_RE.fullmatch(name):
            favs.append(name)
        self.ctx.set_state("favs", favs)
        return self.list()

    def read(self, arg):
        f, _ = self._find(_args(arg).get("name", ""))
        if not f:
            return {"error": "That agent was not found."}
        _, body = _front(f)
        return {"text": body.strip()[:20000]}

    def tried(self, arg):
        name = _args(arg).get("name", "")
        if NAME_RE.fullmatch(name):
            t = dict(self.ctx.get_state("tries", {}))
            t[name] = int(t.get(name, 0)) + 1
            self.ctx.set_state("tries", t)
        return {"ok": True}
