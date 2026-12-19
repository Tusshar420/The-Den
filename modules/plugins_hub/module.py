"""Plugins page backend.

Commands (POST /modules/commands/<name>, body {"arg": "<json>"}):
  plugins-list    every repo (marketplace) and plugin added to Claude on this computer
  plugins-set     {"id", "on": bool}   switch a plugin on or off (edits enabledPlugins in ~/.claude/settings.json)
  plugins-update  {"id"} | {"repo"}    update one plugin, or refresh one repo, using the claude command
  plugins-add     {"repo"}             add a GitHub repo ("owner/name") as a plugin source (does not install anything)

Only plugin names, descriptions and versions are read. Nothing is sent anywhere except the
claude command's own download from GitHub when you press Update or Add.
A module: after a change, POST /modules/plugins_hub/reload - never a restart.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

BASE = Path.home() / ".claude"
SETTINGS = BASE / "settings.json"
INSTALLED = BASE / "plugins" / "installed_plugins.json"
MARKETS = BASE / "plugins" / "known_marketplaces.json"

ID_RE = re.compile(r"[A-Za-z0-9_.-]+@[A-Za-z0-9_.-]+")
NAME_RE = re.compile(r"[A-Za-z0-9_.-]+")
REPO_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*")


def _read(path: Path) -> dict:
    try:
        v = json.loads(path.read_text(encoding="utf-8"))
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def _args(arg) -> dict:
    if isinstance(arg, dict):
        return arg
    try:
        v = json.loads(arg or "{}")
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


def _claude() -> str | None:
    return shutil.which("claude") or next((str(p) for p in (Path.home() / ".local/bin/claude", Path("/opt/homebrew/bin/claude"), Path("/usr/local/bin/claude")) if p.exists()), None)


def _run(args: list[str], timeout=180) -> tuple[bool, str]:
    exe = _claude()
    if not exe:
        return False, "The claude command was not found on this computer."
    try:
        p = subprocess.run([exe, "plugin", *args], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return False, "That took too long and was stopped."
    except OSError as e:
        return False, str(e)
    out = (p.stdout or p.stderr or "").strip()
    return p.returncode == 0, out[-600:]


def _about(install_path: str) -> dict:
    m = _read(Path(install_path) / ".claude-plugin" / "plugin.json") if install_path else {}
    return {"description": str(m.get("description", ""))[:300], "author": (m.get("author") or {}).get("name", "") if isinstance(m.get("author"), dict) else ""}


def _repo_label(src) -> tuple[str, str]:
    """(short text, link) for a marketplace source."""
    if not isinstance(src, dict):
        return "", ""
    kind = src.get("source", "")
    if kind == "github" and src.get("repo"):
        return src["repo"], "https://github.com/" + src["repo"]
    url = src.get("url") or src.get("path") or ""
    return str(url), (str(url) if str(url).startswith("http") else "")


class Module:
    def initialize(self, ctx):
        self.ctx = ctx
        ctx.register_command("plugins-list", self.list, "List added plugin repos and plugins")
        ctx.register_command("plugins-set", self.set_on, "Switch a plugin on or off")
        ctx.register_command("plugins-update", self.update, "Update a plugin or refresh a repo")
        ctx.register_command("plugins-add", self.add, "Add a GitHub repo as a plugin source")

    def list(self, arg=""):
        enabled = _read(SETTINGS).get("enabledPlugins") or {}
        inst = (_read(INSTALLED).get("plugins")) or {}
        known = _read(MARKETS)
        plugins = []
        for pid, entries in inst.items():
            e = (entries or [{}])[0] if isinstance(entries, list) else {}
            name, _, market = pid.partition("@")
            plugins.append({
                "id": pid, "name": name, "repo": market, "version": e.get("version", ""),
                "installed": e.get("installedAt", ""), "updated": e.get("lastUpdated", ""),
                "path": e.get("installPath", ""), "source": e.get("directoryRepositoryKey", ""),
                "on": bool(enabled.get(pid)), **_about(e.get("installPath", "")),
            })
        plugins.sort(key=lambda p: (not p["on"], p["name"]))
        repos = []
        names = set(known) | {p["repo"] for p in plugins}
        for n in sorted(names):
            k = known.get(n) or {}
            label, link = _repo_label(k.get("source"))
            if not label:  # directory-style repos (e.g. anthropic-plugin-directory) - show where the plugins come from
                src = next((p["source"] for p in plugins if p["repo"] == n and p["source"]), "")
                label = src.split("#")[0]
                link = "https://" + label if label.startswith("github.com") else ""
            mine = [p for p in plugins if p["repo"] == n]
            repos.append({"name": n, "label": label, "link": link, "updated": k.get("lastUpdated", ""),
                          "refreshable": n in known, "count": len(mine), "on_count": sum(1 for p in mine if p["on"])})
        return {"repos": repos, "plugins": plugins}

    def set_on(self, arg):
        a = _args(arg)
        pid = a.get("id", "")
        if not ID_RE.fullmatch(pid or ""):
            return {"error": "That plugin was not found."}
        if pid not in ((_read(INSTALLED).get("plugins")) or {}):
            return {"error": "That plugin is not installed."}
        if not SETTINGS.exists():
            return {"error": "Claude's settings file was not found."}
        # Strict read: a settings file that cannot be read or understood is never rewritten (that would
        # wipe the owner's hooks, permissions and model choice).
        try:
            data = json.loads(SETTINGS.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            return {"error": "Claude's settings file could not be read, so nothing was changed: " + str(e)}
        if not isinstance(data, dict):
            return {"error": "Claude's settings file is not in the expected form, so nothing was changed."}
        ep = data.get("enabledPlugins")
        if not isinstance(ep, dict):
            ep = data["enabledPlugins"] = {}
        on = a.get("on")
        ep[pid] = on if isinstance(on, bool) else str(on).strip().lower() in ("1", "true", "yes", "on")
        target = SETTINGS.resolve()           # follow a symlinked settings file instead of replacing the link
        fd, tmp = tempfile.mkstemp(dir=str(target.parent), prefix=".settings-", suffix=".tmp")
        try:
            try:
                shutil.copy2(target, target.with_name(target.name + ".den-backup"))   # one-step undo
                os.chmod(tmp, target.stat().st_mode & 0o777)
            except OSError:
                pass
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
                f.write("\n")
            os.replace(tmp, target)
        except OSError as e:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            return {"error": "Could not save: " + str(e)}
        return {**self.list(), "note": "Takes effect the next time Claude Code starts."}

    def update(self, arg):
        a = _args(arg)
        if a.get("id"):
            if not ID_RE.fullmatch(a["id"]) or a["id"] not in ((_read(INSTALLED).get("plugins")) or {}):
                return {"error": "That plugin was not found."}
            ok, out = _run(["update", a["id"]])
        elif a.get("repo"):
            if not NAME_RE.fullmatch(a["repo"]) or a["repo"] not in _read(MARKETS):
                return {"error": "That repo was not found."}
            ok, out = _run(["marketplace", "update", a["repo"]])
        else:
            return {"error": "Say which plugin or repo."}
        if not ok:
            return {"error": out or "The update did not work."}
        return {**self.list(), "note": (out or "Updated.") + " Restart Claude Code to use the new version."}

    def add(self, arg):
        repo = (_args(arg).get("repo") or "").strip()
        repo = re.sub(r"^https?://github\.com/", "", repo).removesuffix(".git").strip("/")
        if not REPO_RE.fullmatch(repo):
            return {"error": "Type a GitHub repo like owner/name."}
        ok, out = _run(["marketplace", "add", repo])
        if not ok:
            return {"error": out or "Could not add that repo."}
        return {**self.list(), "note": "Repo added. Its plugins are not installed until you choose them."}
