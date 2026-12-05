"""
Hostinger deployments: the Deployments tab on a project's page, like hPanel's Deployments list for a
Node.js "Web App" that redeploys on every push to GitHub.

Where the data comes from: Hostinger's public API, "List NodeJS builds"
  GET https://developers.hostinger.com/api/hosting/v1/accounts/{username}/websites/{domain}/nodejs/builds
      ?page=&per_page=   (Bearer token made in hPanel > API)
Each build has uuid, state (pending / running / completed / failed), created_at, updated_at and
options.source_options: owner, repository, branch, commit {hash, message, author {name, avatar_url}}.
The account username (u123456789) is looked up once from "List websites" (?domain=) and remembered,
unless the project gives it.

The settings are logins in the project's Env & credentials (den_secrets), found by their label:
  HOSTINGER_API_TOKEN   the token (in the password box)            required
  HOSTINGER_DOMAIN      the website, e.g. saatvikvaidya.com        required
  HOSTINGER_USERNAME    the hosting account, e.g. u123456789       optional
A label like "Hostinger API token" counts too. The value is the password, else the username. The token is
only ever sent to Hostinger: nothing here hands it to the page.

Commands (POST /modules/commands/<name>):
  hostinger_projects          {"projects": {"<id>": {"ready": bool}}} for projects with anything Hostinger
                              in Env & credentials (that's when the tab shows)
  hostinger_deploys           arg JSON {"id": 7, "page": 1, "refresh": false} -> {"state": "setup" | "error" | "ok", ...}

A module, so a change here needs POST /modules/hostinger_deploys/reload, never a restart.
"""

import hashlib
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Optional

import db
import den_secrets

API = "https://developers.hostinger.com"
HPANEL = "https://hpanel.hostinger.com/websites"
KEYS = {"token": "HOSTINGER_API_TOKEN", "domain": "HOSTINGER_DOMAIN", "username": "HOSTINGER_USERNAME"}
TIMEOUT = 20
ERROR_SECONDS = 15            # a failed call is remembered this long, so a busy page doesn't hammer Hostinger


def key_of(label: str) -> str:
    """"Hostinger API token" and "HOSTINGER_API_TOKEN" are the same key."""
    return re.sub(r"[^A-Z0-9]+", "_", (label or "").strip().upper()).strip("_")


def clean_domain(v: str) -> str:
    v = (v or "").strip().lower()
    v = re.sub(r"^[a-z]+://", "", v)
    return v.split("/")[0].split(":")[0].strip(".")


class HostingerError(Exception):
    pass


def call(path: str, token: str, query: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    url = API + path + ("?" + urllib.parse.urlencode(query) if query else "")
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token, "Accept": "application/json", "User-Agent": "TheDen/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            said = (json.loads(e.read() or b"{}").get("message") or "").strip()
        except (ValueError, AttributeError):
            said = ""
        if e.code == 401:
            raise HostingerError("Hostinger didn't accept the API token. It may be mistyped, deleted or expired: make a new one in hPanel › API and save it again.")
        if e.code == 403:
            raise HostingerError("This API token isn't allowed to see this website.")
        if e.code == 404:
            raise HostingerError("Hostinger couldn't find this website. Check the domain (and the account username, if you gave one).")
        if e.code == 429:
            raise HostingerError("Hostinger says too many requests. Wait a minute, then press Refresh.")
        raise HostingerError(f"Hostinger answered with an error ({e.code}{': ' + said if said else ''}). Try again in a little while.")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise HostingerError(f"Couldn't reach Hostinger right now ({getattr(e, 'reason', e)}). Check the internet connection and press Refresh.")
    except ValueError:
        raise HostingerError("Hostinger sent back something that isn't readable. Try again in a little while.")


def build_view(b: dict[str, Any]) -> dict[str, Any]:
    src = ((b.get("options") or {}).get("source_options")) or {}
    commit = src.get("commit") or {}
    author = commit.get("author") or {}
    sha = commit.get("hash") or ""
    owner, repo = src.get("owner") or "", src.get("repository") or ""
    return {"id": b.get("uuid") or "", "state": b.get("state") or "", "time": b.get("created_at") or "", "updated": b.get("updated_at") or "",
            "author": author.get("name") or "", "avatar": author.get("avatar_url") or "", "branch": src.get("branch") or "",
            "sha": sha, "short": sha[:8], "message": (commit.get("message") or "").strip(),
            "repo": f"{owner}/{repo}" if owner and repo else "",
            "commit_url": f"https://github.com/{owner}/{repo}/commit/{sha}" if owner and repo and sha else "",
            "source": ((b.get("options") or {}).get("source_type")) or "", "current": False}


class Module:
    def initialize(self, ctx):
        self.ctx = ctx
        self.cache: dict[tuple, tuple[float, dict[str, Any]]] = {}
        self.lock = threading.Lock()
        ctx.register_command("hostinger_projects", lambda arg: self.projects(), "Projects with Hostinger settings in Env & credentials")
        ctx.register_command("hostinger_deploys", lambda arg: self.deploys(json.loads(arg or "{}")), "A project's Hostinger deployments")

    # ---- settings from Env & credentials --------------------------------------------------------
    def projects(self) -> dict[str, Any]:
        """Which projects get the tab: anything Hostinger among their logins. Plain columns only, nothing decrypted."""
        try:
            with db._lock:
                rows = [dict(r) for r in db.get_conn().execute("SELECT project_id, label, platform, url FROM den_credentials").fetchall()]
        except Exception:          # no credentials table yet (Env & credentials never opened)
            rows = []
        out: dict[str, dict[str, Any]] = {}
        for r in rows:
            k = key_of(r["label"])
            if r["platform"] == "Hostinger" or k.startswith("HOSTINGER") or "hostinger" in (r["url"] or "").lower():
                p = out.setdefault(str(r["project_id"]), {"ready": False, "_keys": set()})
                p["_keys"].add(k)
        for p in out.values():
            p["ready"] = {KEYS["token"], KEYS["domain"]} <= p.pop("_keys")
        return {"projects": out}

    def settings(self, pid: int) -> dict[str, Any]:
        found: dict[str, dict[str, Any]] = {}
        for c in den_secrets.list_creds(pid):
            k = key_of(c["label"])
            for name, want in KEYS.items():
                if k == want and name not in found:
                    found[name] = c
        out: dict[str, Any] = {"hpanel": HPANEL}
        for name, c in found.items():
            val = den_secrets.cred_password(c["id"]).get("password", "") if c.get("has_password") else ""
            val = (val or c.get("username") or "").strip()
            if name == "domain":
                val = clean_domain(val or c.get("url") or "")
            out[name] = val
            if "hostinger" in (c.get("url") or "").lower():
                out["hpanel"] = c["url"]
        return out

    # ---- the list --------------------------------------------------------------------------------
    def username(self, token: str, domain: str) -> str:
        known = self.ctx.get_state("usernames", {})
        known = known if isinstance(known, dict) else {}
        if known.get(domain):
            return known[domain]
        r = call("/api/hosting/v1/websites", token, {"domain": domain, "per_page": 100})
        sites = [w for w in (r.get("data") or []) if clean_domain(w.get("domain") or "") == domain and w.get("username")]
        if not sites:
            raise HostingerError(f"Hostinger has no website called {domain} for this API token. Check HOSTINGER_DOMAIN in Env & credentials.")
        self.ctx.set_state("usernames", {**known, domain: sites[0]["username"]})
        return sites[0]["username"]

    def deploys(self, arg: dict[str, Any]) -> dict[str, Any]:
        try:
            pid = int(arg.get("id"))
        except (TypeError, ValueError):
            return {"error": "Which project?"}
        if not db.get_project(pid):
            return {"error": "Project not found"}
        page = max(1, int(arg.get("page") or 1))
        try:
            st = self.settings(pid)
        except Exception as e:          # e.g. the Keychain isn't available
            return {"state": "error", "error": f"Couldn't read Env & credentials: {getattr(e, 'detail', e)}"}
        missing = [KEYS[n] for n in ("token", "domain") if not st.get(n)]
        if missing:
            return {"state": "setup", "missing": missing, "keys": KEYS, "hpanel": st["hpanel"]}
        token, domain = st["token"], st["domain"]
        # The token's fingerprint is part of the key, so a changed token or domain is fetched fresh.
        key = (pid, page, hashlib.sha256(token.encode()).hexdigest()[:16], domain, st.get("username") or "")
        now = time.time()
        with self.lock:
            hit = self.cache.get(key)
        if hit and not arg.get("refresh") and now < hit[0]:
            return {**hit[1], "cached": True}
        try:
            user = st.get("username") or self.username(token, domain)
            per = max(1, min(100, int(self.ctx.config.get("per_page") or 25)))
            r = call(f"/api/hosting/v1/accounts/{urllib.parse.quote(user)}/websites/{urllib.parse.quote(domain)}/nodejs/builds", token, {"page": page, "per_page": per})
            items = [build_view(b) for b in (r.get("data") or [])]
            items.sort(key=lambda x: x["time"], reverse=True)
            if page == 1:
                live = next((x for x in items if x["state"] == "completed"), None)
                if live:
                    live["current"] = True
            meta = r.get("meta") or {}
            total = int(meta.get("total") or len(items))
            out = {"state": "ok", "domain": domain, "username": user, "hpanel": st["hpanel"], "page": page, "per_page": per, "total": total,
                   "more": page * per < total, "deploys": items, "repo": next((x["repo"] for x in items if x["repo"]), ""),
                   "branch": next((x["branch"] for x in items if x["branch"]), ""), "fetched_at": db._now()}
            ttl = max(5, int(self.ctx.config.get("cache_seconds") or 60))
        except HostingerError as e:
            out, ttl = {"state": "error", "error": str(e), "domain": domain, "hpanel": st["hpanel"], "fetched_at": db._now()}, ERROR_SECONDS
        with self.lock:
            self.cache = {k: v for k, v in self.cache.items() if v[0] > now}
            self.cache[key] = (now + ttl, out)
        return {**out, "cached": False}
